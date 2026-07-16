"""Multi-Agent Orchestrator: parallel execution over an :class:`AgentRegistry`.

Architecture
------------

    Orchestrator
        ↓
    AgentRegistry
        ↓
    Agents (parallel, per-agent retry/timeout)
        ↓
    Shared EventBus
        ↓
    ResultAggregator

Every registered agent's own EventBus is chained into a shared
orchestrator-level bus so subscribers see the full task lifecycle across
all agents. Execution runs concurrently via ``asyncio.gather`` with an
optional concurrency cap and per-agent timeout override.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from agents.framework.aggregator import AggregatedRun, ResultAggregator
from agents.framework.events import AgentEvent, EventBus, EventType
from agents.framework.models import AgentResult, Task, TaskStatus
from agents.framework.registry import AgentRegistry


def _now() -> datetime:
    return datetime.now(timezone.utc)


class MultiAgentOrchestrator:
    """Runs many agents concurrently and aggregates their results."""

    def __init__(
        self,
        registry: AgentRegistry | None = None,
        *,
        events: EventBus | None = None,
        aggregator: ResultAggregator | None = None,
        max_concurrency: int | None = None,
    ) -> None:
        self.registry = registry or AgentRegistry()
        self.events = events or EventBus()
        self.aggregator = aggregator or ResultAggregator()
        self.max_concurrency = max_concurrency
        self._chained: set[str] = set()

    # ------------------------------------------------------------- lifecycle
    async def start(self) -> None:
        self._chain_agent_events()
        await self.registry.start_all()

    async def stop(self) -> None:
        await self.registry.stop_all()

    def _chain_agent_events(self) -> None:
        """Forward every agent's events to the orchestrator's shared bus."""
        for agent in self.registry.all():
            name = agent.config.name
            if name in self._chained:
                continue

            async def _forward(event: AgentEvent) -> None:
                await self.events.publish(event)

            agent.events.subscribe(_forward)
            self._chained.add(name)

    # -------------------------------------------------------------- execute
    async def run(
        self,
        tasks: dict[str, Task | Any],
        *,
        run_id: str | None = None,
        continue_on_error: bool = True,
        per_agent_timeout_s: float | None = None,
    ) -> AggregatedRun:
        """Execute ``{agent_name: Task}`` concurrently and aggregate.

        Non-``Task`` inputs are wrapped as ``Task(input=<value>)``.
        Unknown agent names raise ``KeyError`` before any execution starts.
        Per-agent failures are captured in the aggregate; when
        ``continue_on_error`` is ``False`` a single failure cancels the
        remaining in-flight agents.
        """
        run_id = run_id or f"run_{uuid.uuid4().hex[:12]}"
        self._chain_agent_events()

        # Validate up-front so the caller gets a clear error.
        for name in tasks:
            self.registry.get(name)

        started = _now()
        await self.events.publish(AgentEvent(
            type=EventType.CUSTOM, agent="orchestrator",
            payload={"kind": "run.started", "run_id": run_id,
                     "agents": list(tasks)},
        ))

        sem = (
            asyncio.Semaphore(self.max_concurrency)
            if self.max_concurrency
            else None
        )

        async def _one(name: str, payload: Task | Any) -> tuple[str, AgentResult]:
            agent = self.registry.get(name)
            task = payload if isinstance(payload, Task) else Task(input=payload)
            if per_agent_timeout_s is not None:
                agent.config.timeout_s = per_agent_timeout_s
            if sem is not None:
                async with sem:
                    return name, await agent.run(task)
            return name, await agent.run(task)

        coros = [_one(n, t) for n, t in tasks.items()]
        results: dict[str, AgentResult] = {}
        errors: dict[str, str] = {}

        if continue_on_error:
            gathered = await asyncio.gather(*coros, return_exceptions=True)
            for pair in gathered:
                if isinstance(pair, BaseException):
                    errors[f"unknown_{len(errors)}"] = f"{type(pair).__name__}: {pair}"
                    continue
                name, res = pair
                results[name] = res
        else:
            pending = [asyncio.create_task(c) for c in coros]
            try:
                for coro in asyncio.as_completed(pending):
                    name, res = await coro
                    results[name] = res
                    if res.status not in (TaskStatus.SUCCEEDED,):
                        for p in pending:
                            if not p.done():
                                p.cancel()
                        raise RuntimeError(
                            f"agent {name} finished with {res.status.value}"
                        )
            except Exception as exc:  # noqa: BLE001
                errors["fatal"] = str(exc)

        finished = _now()
        agg = self.aggregator.aggregate(
            run_id, results,
            started_at=started, finished_at=finished, errors=errors,
        )

        await self.events.publish(AgentEvent(
            type=EventType.CUSTOM, agent="orchestrator",
            payload={"kind": "run.finished", "run_id": run_id,
                     "succeeded": agg.succeeded, "failed": agg.failed,
                     "timeout": agg.timeout, "duration_ms": agg.duration_ms},
        ))
        return agg

    # ---------------------------------------------------------------- health
    async def health(self) -> dict[str, Any]:
        reports = await self.registry.health_all()
        return {
            name: {"status": r.status.value, "checks": dict(r.checks)}
            for name, r in reports.items()
        }

