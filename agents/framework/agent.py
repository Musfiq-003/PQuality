"""The `Agent` composes every framework primitive into a runnable unit."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from agents.framework.context import AgentContext
from agents.framework.events import AgentEvent, EventBus, EventListener, EventType
from agents.framework.executor import Executor, ExecutorMiddleware, _Pipeline
from agents.framework.health import HealthCheck, HealthReport, HealthStatus
from agents.framework.logger import AgentLogger
from agents.framework.memory import BufferMemory, Memory
from agents.framework.models import (
    AgentConfig,
    AgentResult,
    AgentStatus,
    Task,
    TaskStatus,
)
from agents.framework.plugin import AgentPlugin, PluginRegistry


def _now():
    return datetime.now(timezone.utc)


class Agent:
    """Composable agent: Task + Memory + Context + Events + Executor +
    Result + Logger + HealthCheck + Retry + Timeout, all pluggable.
    """

    def __init__(
        self,
        config: AgentConfig,
        executor: Executor,
        *,
        memory: Memory | None = None,
        events: EventBus | None = None,
        health: HealthCheck | None = None,
        logger: AgentLogger | None = None,
        middleware: list[ExecutorMiddleware] | None = None,
        plugins: list[AgentPlugin] | None = None,
    ) -> None:
        self.config = config
        self.executor = executor
        self.memory: Memory = memory or BufferMemory(config.max_memory_items)
        self.events = events or EventBus()
        self.health = health or HealthCheck()
        self.logger = logger or AgentLogger(config.name, level=config.log_level)
        self.middleware: list[ExecutorMiddleware] = list(middleware or [])
        self.plugins = PluginRegistry()
        self.status: AgentStatus = AgentStatus.IDLE
        for p in plugins or []:
            self.use(p)

    # ---------------------------------------------------------------- plugins
    def use(self, plugin: AgentPlugin) -> "Agent":
        self.plugins.register(plugin)
        plugin.setup(self)
        return self

    def remove(self, name: str) -> None:
        p = self.plugins.unregister(name)
        if p and hasattr(p, "teardown"):
            p.teardown(self)

    def add_middleware(self, mw: ExecutorMiddleware) -> None:
        self.middleware.append(mw)

    def on(self, event_type: EventType | None,
           listener: EventListener) -> None:
        self.events.subscribe(listener, types=[event_type] if event_type else None)

    # ---------------------------------------------------------------- health
    async def check_health(self) -> HealthReport:
        report = await self.health.run()
        mapping = {
            HealthStatus.HEALTHY: AgentStatus.HEALTHY,
            HealthStatus.DEGRADED: AgentStatus.DEGRADED,
            HealthStatus.UNHEALTHY: AgentStatus.UNHEALTHY,
        }
        new_status = mapping[report.status]
        if new_status != self.status:
            self.status = new_status
            await self.events.publish(AgentEvent(
                type=EventType.HEALTH_CHANGED,
                agent=self.config.name,
                payload={"status": self.status.value, "report": report.model_dump()},
            ))
        return report

    # ---------------------------------------------------------------- lifecycle
    async def start(self) -> None:
        self.status = AgentStatus.IDLE
        await self.events.publish(AgentEvent(
            type=EventType.AGENT_STARTED, agent=self.config.name,
        ))

    async def stop(self) -> None:
        self.status = AgentStatus.STOPPED
        await self.events.publish(AgentEvent(
            type=EventType.AGENT_STOPPED, agent=self.config.name,
        ))

    # ---------------------------------------------------------------- run
    async def run(self, task: Task) -> AgentResult:
        result = AgentResult(agent=self.config.name, task_id=task.id)
        ctx = AgentContext(
            agent=self.config.name,
            task=task,
            memory=self.memory,
            logger=self.logger,
            events=self.events,
        )

        await self.events.publish(AgentEvent(
            type=EventType.TASK_RECEIVED, agent=self.config.name,
            payload={"task_id": task.id, "kind": task.kind},
        ))

        pipeline = _Pipeline(self.executor, self.middleware)
        policy = self.config.retry
        timeout = self.config.timeout_s
        self.status = AgentStatus.RUNNING
        result.started_at = _now()

        await self.events.publish(AgentEvent(
            type=EventType.TASK_STARTED, agent=self.config.name,
            payload={"task_id": task.id},
        ))

        try:
            for attempt in range(1, policy.max_attempts + 1):
                result.attempts = attempt
                try:
                    coro = pipeline.run(ctx)
                    if timeout is not None:
                        value = await asyncio.wait_for(coro, timeout=timeout)
                    else:
                        value = await coro
                    result.output = value
                    result.status = TaskStatus.SUCCEEDED
                    await self.events.publish(AgentEvent(
                        type=EventType.TASK_SUCCEEDED, agent=self.config.name,
                        payload={"task_id": task.id, "attempts": attempt},
                    ))
                    break
                except asyncio.TimeoutError:
                    result.status = TaskStatus.TIMEOUT
                    result.error = f"timeout after {timeout}s"
                    self.logger.warning("task timeout", task_id=task.id,
                                        attempt=attempt, timeout_s=timeout)
                    await self.events.publish(AgentEvent(
                        type=EventType.TASK_TIMEOUT, agent=self.config.name,
                        payload={"task_id": task.id, "attempt": attempt},
                    ))
                    if attempt >= policy.max_attempts:
                        break
                    await self._retry_wait(task, attempt, policy)
                except Exception as exc:
                    result.error = f"{type(exc).__name__}: {exc}"
                    self.logger.error("task error", task_id=task.id,
                                      attempt=attempt, error=result.error)
                    if attempt < policy.max_attempts and policy.matches(exc):
                        await self._retry_wait(task, attempt, policy)
                        continue
                    result.status = TaskStatus.FAILED
                    await self.events.publish(AgentEvent(
                        type=EventType.TASK_FAILED, agent=self.config.name,
                        payload={"task_id": task.id, "error": result.error},
                    ))
                    break
        finally:
            result.finished_at = _now()
            result.logs = list(self.logger.records)
            self.logger.clear()
            self.status = AgentStatus.IDLE

        return result

    async def _retry_wait(self, task: Task, attempt: int, policy) -> None:
        delay = policy.delay_for(attempt)
        await self.events.publish(AgentEvent(
            type=EventType.TASK_RETRYING, agent=self.config.name,
            payload={"task_id": task.id, "attempt": attempt, "delay_s": delay},
        ))
        await asyncio.sleep(delay)
