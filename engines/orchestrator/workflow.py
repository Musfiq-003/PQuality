"""Fluent workflow builder + task context."""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from engines.orchestrator.models import RetryPolicy, TaskSpec, WorkflowSpec


class TaskContext:
    """Passed as the first argument to every task function.

    Exposes workflow inputs and the results of already-completed tasks.
    """

    def __init__(
        self,
        *,
        run_id: str,
        workflow_id: str,
        task_id: str,
        attempt: int,
        inputs: dict[str, Any],
        upstream: dict[str, Any],
    ) -> None:
        self.run_id = run_id
        self.workflow_id = workflow_id
        self.task_id = task_id
        self.attempt = attempt
        self.inputs = inputs
        self.upstream = upstream  # {task_id: return_value}

    def result_of(self, task_id: str, default: Any = None) -> Any:
        return self.upstream.get(task_id, default)


class WorkflowBuilder:
    """Declarative builder for a `WorkflowSpec`."""

    def __init__(self, workflow_id: str, name: str | None = None,
                 max_parallelism: int = 8) -> None:
        self._id = workflow_id
        self._name = name or workflow_id
        self._tasks: dict[str, TaskSpec] = {}
        self._max_parallelism = max_parallelism
        self._metadata: dict[str, Any] = {}

    def task(
        self,
        task_id: str,
        fn: Callable[..., Awaitable[Any]],
        *,
        depends_on: list[str] | None = None,
        kwargs: dict[str, Any] | None = None,
        retry: RetryPolicy | None = None,
        timeout_s: float | None = None,
        continue_on_error: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> "WorkflowBuilder":
        if task_id in self._tasks:
            raise ValueError(f"Duplicate task id: {task_id}")
        self._tasks[task_id] = TaskSpec(
            id=task_id, fn=fn,
            depends_on=depends_on or [],
            kwargs=kwargs or {},
            retry=retry or RetryPolicy(),
            timeout_s=timeout_s,
            continue_on_error=continue_on_error,
            metadata=metadata or {},
        )
        return self

    def metadata(self, **kv: Any) -> "WorkflowBuilder":
        self._metadata.update(kv)
        return self

    def build(self) -> WorkflowSpec:
        # Validate DAG: dependencies must exist and be acyclic.
        for t in self._tasks.values():
            for dep in t.depends_on:
                if dep not in self._tasks:
                    raise ValueError(
                        f"Task {t.id!r} depends on unknown task {dep!r}"
                    )
        self._assert_acyclic()
        return WorkflowSpec(
            id=self._id,
            name=self._name,
            tasks=list(self._tasks.values()),
            max_parallelism=self._max_parallelism,
            metadata=self._metadata,
        )

    def _assert_acyclic(self) -> None:
        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {tid: WHITE for tid in self._tasks}

        def visit(tid: str, path: list[str]) -> None:
            state = color[tid]
            if state == GRAY:
                cycle = " -> ".join(path + [tid])
                raise ValueError(f"Cycle detected in workflow: {cycle}")
            if state == BLACK:
                return
            color[tid] = GRAY
            for dep in self._tasks[tid].depends_on:
                visit(dep, path + [tid])
            color[tid] = BLACK

        for tid in self._tasks:
            visit(tid, [])
