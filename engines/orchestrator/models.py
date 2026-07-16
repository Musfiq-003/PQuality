"""Data models for the workflow orchestrator."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Awaitable

from pydantic import BaseModel, ConfigDict, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TaskStatus(str, Enum):
    PENDING = "pending"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    RETRYING = "retrying"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RetryPolicy(BaseModel):
    """Exponential backoff with optional jitter and per-exception filter."""

    max_attempts: int = Field(1, ge=1)
    initial_delay_s: float = 1.0
    max_delay_s: float = 60.0
    backoff_factor: float = 2.0
    jitter_s: float = 0.0
    retry_on: tuple[str, ...] = Field(
        default=("Exception",),
        description="Fully-qualified or bare exception class names to retry on.",
    )

    def delay_for(self, attempt: int) -> float:
        import random
        delay = self.initial_delay_s * (self.backoff_factor ** max(0, attempt - 1))
        delay = min(delay, self.max_delay_s)
        if self.jitter_s > 0:
            delay += random.uniform(0, self.jitter_s)
        return delay

    def matches(self, exc: BaseException) -> bool:
        names = {t.__name__ for t in type(exc).__mro__}
        return any(name in names for name in self.retry_on)


class TaskSpec(BaseModel):
    """Declarative task definition."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: str
    fn: Callable[..., Awaitable[Any]]
    depends_on: list[str] = Field(default_factory=list)
    kwargs: dict[str, Any] = Field(default_factory=dict)
    retry: RetryPolicy = Field(default_factory=RetryPolicy)
    timeout_s: float | None = None
    # Continue the workflow even if this task ultimately fails.
    continue_on_error: bool = False
    # Metadata for observability.
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowSpec(BaseModel):
    """A workflow is a set of task specs identified by id."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: str
    name: str
    tasks: list[TaskSpec]
    max_parallelism: int = Field(8, ge=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class TaskResult(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    task_id: str
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: str | None = None
    attempts: int = 0
    started_at: datetime | None = None
    finished_at: datetime | None = None


class WorkflowRun(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: str
    workflow_id: str
    status: WorkflowStatus = WorkflowStatus.PENDING
    inputs: dict[str, Any] = Field(default_factory=dict)
    results: dict[str, TaskResult] = Field(default_factory=dict)
    started_at: datetime = Field(default_factory=_now)
    finished_at: datetime | None = None
    error: str | None = None

    def aggregate(self) -> dict[str, Any]:
        """Return a `{task_id: result}` map for all succeeded tasks."""
        return {
            tid: tr.result
            for tid, tr in self.results.items()
            if tr.status == TaskStatus.SUCCEEDED
        }
