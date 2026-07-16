"""Core orchestrator: registers workflows, executes runs, handles retries,
cancellation, and result aggregation.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from engines.orchestrator.models import (
    TaskResult,
    TaskSpec,
    TaskStatus,
    WorkflowRun,
    WorkflowSpec,
    WorkflowStatus,
)
from engines.orchestrator.scheduler import Scheduler
from engines.orchestrator.state import InMemoryStateStore, StateStoreProtocol
from engines.orchestrator.workflow import TaskContext

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowOrchestrator:
    """Registers `WorkflowSpec`s and executes them.

    Concurrency: each run creates its own `Scheduler`; `max_parallelism`
    bounds the number of concurrent tasks *per run*. Multiple runs may
    execute concurrently.
    """

    def __init__(self, state: StateStoreProtocol | None = None) -> None:
        self._workflows: dict[str, WorkflowSpec] = {}
        self._state: StateStoreProtocol = state or InMemoryStateStore()
        self._cancels: dict[str, asyncio.Event] = {}

    # ---------------------------------------------------------------- registry
    def register(self, spec: WorkflowSpec) -> WorkflowSpec:
        self._workflows[spec.id] = spec
        return spec

    def unregister(self, workflow_id: str) -> None:
        self._workflows.pop(workflow_id, None)

    def get(self, workflow_id: str) -> WorkflowSpec:
        try:
            return self._workflows[workflow_id]
        except KeyError as e:
            raise KeyError(f"Unknown workflow: {workflow_id!r}") from e

    def list_workflows(self) -> list[WorkflowSpec]:
        return list(self._workflows.values())

    # ---------------------------------------------------------------- state
    @property
    def state(self) -> StateStoreProtocol:
        return self._state

    async def cancel(self, run_id: str) -> None:
        ev = self._cancels.get(run_id)
        if ev is not None:
            ev.set()

    # --------------------------------------------------------------- execution
    async def run(
        self,
        workflow_id: str,
        inputs: dict[str, Any] | None = None,
        *,
        run_id: str | None = None,
    ) -> WorkflowRun:
        spec = self.get(workflow_id)
        run = WorkflowRun(
            id=run_id or f"run_{uuid.uuid4().hex[:12]}",
            workflow_id=workflow_id,
            status=WorkflowStatus.RUNNING,
            inputs=inputs or {},
            results={t.id: TaskResult(task_id=t.id) for t in spec.tasks},
        )
        cancel = asyncio.Event()
        self._cancels[run.id] = cancel
        await self._state.save_run(run)

        try:
            await self._execute(spec, run, cancel)
        except Exception as exc:  # pragma: no cover - defensive
            run.status = WorkflowStatus.FAILED
            run.error = f"{type(exc).__name__}: {exc}"
            logger.exception("workflow %s crashed", run.id)
        finally:
            run.finished_at = _now()
            if run.status == WorkflowStatus.RUNNING:
                run.status = WorkflowStatus.SUCCEEDED
            await self._state.save_run(run)
            self._cancels.pop(run.id, None)

        return run

    # ---------------------------------------------------------------- loop
    async def _execute(
        self,
        spec: WorkflowSpec,
        run: WorkflowRun,
        cancel: asyncio.Event,
    ) -> None:
        scheduler = Scheduler(spec)
        in_flight: dict[str, asyncio.Task[TaskResult]] = {}

        while not scheduler.finished:
            if cancel.is_set():
                for t in in_flight.values():
                    t.cancel()
                run.status = WorkflowStatus.CANCELLED
                return

            ready = scheduler.ready()
            for task_spec in ready:
                scheduler.mark_running([task_spec.id])
                coro = self._run_task(spec, run, task_spec, scheduler.semaphore)
                in_flight[task_spec.id] = asyncio.create_task(coro)

            if not in_flight:
                # Nothing runnable and nothing running: deadlock (should not happen).
                break

            done, _ = await asyncio.wait(
                in_flight.values(),
                return_when=asyncio.FIRST_COMPLETED,
            )
            for finished in done:
                result = finished.result()
                del in_flight[result.task_id]
                run.results[result.task_id] = result
                await self._state.save_task(run.id, result)
                await self._state.save_run(run)

                scheduler.mark_done(result.task_id, result.status)
                if result.status == TaskStatus.FAILED:
                    task_spec = next(t for t in spec.tasks if t.id == result.task_id)
                    if not task_spec.continue_on_error:
                        for cid in scheduler.cancel_downstream(result.task_id):
                            run.results[cid].status = TaskStatus.SKIPPED
                            await self._state.save_task(run.id, run.results[cid])
                        run.status = WorkflowStatus.FAILED

        # Final status roll-up.
        if run.status == WorkflowStatus.RUNNING:
            any_failed = any(r.status == TaskStatus.FAILED
                             for r in run.results.values())
            run.status = WorkflowStatus.FAILED if any_failed else WorkflowStatus.SUCCEEDED

    # -------------------------------------------------------------- one task
    async def _run_task(
        self,
        spec: WorkflowSpec,
        run: WorkflowRun,
        task: TaskSpec,
        semaphore: asyncio.Semaphore,
    ) -> TaskResult:
        result = run.results[task.id]
        upstream = {
            dep: run.results[dep].result
            for dep in task.depends_on
            if dep in run.results
        }

        async with semaphore:
            result.status = TaskStatus.RUNNING
            result.started_at = _now()
            await self._state.save_task(run.id, result)

            for attempt in range(1, task.retry.max_attempts + 1):
                result.attempts = attempt
                ctx = TaskContext(
                    run_id=run.id, workflow_id=spec.id, task_id=task.id,
                    attempt=attempt, inputs=run.inputs, upstream=upstream,
                )
                try:
                    coro = task.fn(ctx, **task.kwargs)
                    if task.timeout_s is not None:
                        value = await asyncio.wait_for(coro, timeout=task.timeout_s)
                    else:
                        value = await coro
                    result.result = value
                    result.status = TaskStatus.SUCCEEDED
                    result.error = None
                    break
                except asyncio.CancelledError:
                    result.status = TaskStatus.CANCELLED
                    result.error = "cancelled"
                    raise
                except Exception as exc:
                    result.error = f"{type(exc).__name__}: {exc}"
                    should_retry = (
                        attempt < task.retry.max_attempts
                        and task.retry.matches(exc)
                    )
                    if not should_retry:
                        result.status = TaskStatus.FAILED
                        logger.warning(
                            "task %s failed after %d attempt(s): %s",
                            task.id, attempt, result.error,
                        )
                        break
                    result.status = TaskStatus.RETRYING
                    await self._state.save_task(run.id, result)
                    await asyncio.sleep(task.retry.delay_for(attempt))

            result.finished_at = _now()
            return result
