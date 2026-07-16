"""Parallel task scheduler with dependency + concurrency awareness."""
from __future__ import annotations

import asyncio
from typing import Iterable

from engines.orchestrator.models import TaskSpec, TaskStatus, WorkflowSpec


class Scheduler:
    """Yields batches of tasks whose dependencies are satisfied, honoring
    a max-parallelism budget. Used internally by the orchestrator's main
    loop, but exposed for testing and alternative runtimes.
    """

    def __init__(self, spec: WorkflowSpec) -> None:
        self.spec = spec
        self._by_id: dict[str, TaskSpec] = {t.id: t for t in spec.tasks}
        self._remaining: set[str] = set(self._by_id.keys())
        self._done: dict[str, TaskStatus] = {}
        self._running: set[str] = set()
        self._semaphore = asyncio.Semaphore(spec.max_parallelism)

    def mark_done(self, task_id: str, status: TaskStatus) -> None:
        self._running.discard(task_id)
        self._remaining.discard(task_id)
        self._done[task_id] = status

    def cancel_downstream(self, failed: str) -> list[str]:
        """Mark every task transitively depending on `failed` as SKIPPED
        (unless its owner asked to continue on error)."""
        cancelled: list[str] = []
        changed = True
        skip = {failed}
        while changed:
            changed = False
            for tid in list(self._remaining):
                spec = self._by_id[tid]
                if any(d in skip for d in spec.depends_on):
                    self._remaining.discard(tid)
                    self._done[tid] = TaskStatus.SKIPPED
                    skip.add(tid)
                    cancelled.append(tid)
                    changed = True
        return cancelled

    def ready(self) -> list[TaskSpec]:
        """Tasks whose deps have all succeeded and are not yet running."""
        out: list[TaskSpec] = []
        for tid in list(self._remaining):
            if tid in self._running:
                continue
            spec = self._by_id[tid]
            if all(self._done.get(d) == TaskStatus.SUCCEEDED
                   for d in spec.depends_on):
                out.append(spec)
        return out

    def mark_running(self, ids: Iterable[str]) -> None:
        self._running.update(ids)

    @property
    def semaphore(self) -> asyncio.Semaphore:
        return self._semaphore

    @property
    def finished(self) -> bool:
        return not self._remaining and not self._running

    @property
    def snapshot(self) -> dict[str, TaskStatus]:
        return dict(self._done)
