"""Pluggable state stores for workflow runs."""
from __future__ import annotations

import asyncio
from typing import Protocol

from engines.orchestrator.models import TaskResult, WorkflowRun


class StateStoreProtocol(Protocol):
    async def save_run(self, run: WorkflowRun) -> None: ...
    async def load_run(self, run_id: str) -> WorkflowRun | None: ...
    async def save_task(self, run_id: str, result: TaskResult) -> None: ...
    async def list_runs(self, workflow_id: str | None = None) -> list[WorkflowRun]: ...
    async def delete_run(self, run_id: str) -> None: ...


class InMemoryStateStore:
    """Thread/task-safe in-memory implementation. Suitable for tests and
    single-process production deployments; swap out for Redis/Postgres for
    multi-worker durability."""

    def __init__(self) -> None:
        self._runs: dict[str, WorkflowRun] = {}
        self._lock = asyncio.Lock()

    async def save_run(self, run: WorkflowRun) -> None:
        async with self._lock:
            self._runs[run.id] = run.model_copy(deep=True)

    async def load_run(self, run_id: str) -> WorkflowRun | None:
        async with self._lock:
            r = self._runs.get(run_id)
            return r.model_copy(deep=True) if r else None

    async def save_task(self, run_id: str, result: TaskResult) -> None:
        async with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                return
            run.results[result.task_id] = result.model_copy(deep=True)

    async def list_runs(self, workflow_id: str | None = None) -> list[WorkflowRun]:
        async with self._lock:
            runs = list(self._runs.values())
            if workflow_id:
                runs = [r for r in runs if r.workflow_id == workflow_id]
            return [r.model_copy(deep=True) for r in runs]

    async def delete_run(self, run_id: str) -> None:
        async with self._lock:
            self._runs.pop(run_id, None)
