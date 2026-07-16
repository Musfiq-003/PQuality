"""Aggregate :class:`AgentResult`s from a multi-agent run."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agents.framework.models import AgentResult, TaskStatus


class AggregatedRun(BaseModel):
    """Aggregate view over one orchestrator invocation."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    run_id: str
    started_at: datetime | None = None
    finished_at: datetime | None = None
    total: int = 0
    succeeded: int = 0
    failed: int = 0
    timeout: int = 0
    cancelled: int = 0
    results: dict[str, AgentResult] = Field(default_factory=dict)
    errors: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def duration_ms(self) -> float | None:
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds() * 1000
        return None

    @property
    def success(self) -> bool:
        return self.failed == 0 and self.timeout == 0 and self.cancelled == 0


class ResultAggregator:
    """Reduces a list of ``(agent_name, AgentResult)`` into an
    :class:`AggregatedRun`."""

    def aggregate(
        self,
        run_id: str,
        results: dict[str, AgentResult],
        *,
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
        errors: dict[str, str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AggregatedRun:
        agg = AggregatedRun(
            run_id=run_id,
            started_at=started_at,
            finished_at=finished_at,
            total=len(results),
            results=results,
            errors=dict(errors or {}),
            metadata=dict(metadata or {}),
        )
        for r in results.values():
            if r.status is TaskStatus.SUCCEEDED:
                agg.succeeded += 1
            elif r.status is TaskStatus.FAILED:
                agg.failed += 1
            elif r.status is TaskStatus.TIMEOUT:
                agg.timeout += 1
            elif r.status is TaskStatus.CANCELLED:
                agg.cancelled += 1
        return agg
