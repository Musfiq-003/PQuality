"""Core data models for the Agent Framework."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    STOPPED = "stopped"


class RetryPolicy(BaseModel):
    max_attempts: int = Field(1, ge=1)
    initial_delay_s: float = 0.5
    max_delay_s: float = 30.0
    backoff_factor: float = 2.0
    jitter_s: float = 0.0
    retry_on: tuple[str, ...] = ("Exception",)

    def delay_for(self, attempt: int) -> float:
        import random
        delay = min(
            self.initial_delay_s * (self.backoff_factor ** max(0, attempt - 1)),
            self.max_delay_s,
        )
        if self.jitter_s > 0:
            delay += random.uniform(0, self.jitter_s)
        return delay

    def matches(self, exc: BaseException) -> bool:
        names = {t.__name__ for t in type(exc).__mro__}
        return any(n in names for n in self.retry_on)


class Task(BaseModel):
    """Unit of work handed to an agent."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: str = Field(default_factory=lambda: _uid("task"))
    kind: str = "generic"
    input: Any = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=_now)


class AgentConfig(BaseModel):
    """Static configuration for an agent instance."""

    name: str
    description: str = ""
    timeout_s: float | None = 60.0
    retry: RetryPolicy = Field(default_factory=RetryPolicy)
    max_memory_items: int = 100
    log_level: str = "INFO"
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentResult(BaseModel):
    """Outcome of running a `Task` through an agent."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: str = Field(default_factory=lambda: _uid("res"))
    agent: str
    task_id: str
    status: TaskStatus = TaskStatus.PENDING
    output: Any = None
    error: str | None = None
    attempts: int = 0
    started_at: datetime | None = None
    finished_at: datetime | None = None
    logs: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def duration_ms(self) -> float | None:
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds() * 1000
        return None
