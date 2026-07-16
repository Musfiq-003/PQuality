"""Health check subsystem."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Awaitable, Callable

from pydantic import BaseModel, Field


class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class HealthReport(BaseModel):
    status: HealthStatus = HealthStatus.HEALTHY
    checks: dict[str, str] = Field(default_factory=dict)
    detail: dict[str, Any] = Field(default_factory=dict)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


CheckFn = Callable[[], Awaitable[tuple[HealthStatus, str]]]


class HealthCheck:
    """Aggregates named async checks. Overall status is the worst check."""

    _RANK = {
        HealthStatus.HEALTHY: 0,
        HealthStatus.DEGRADED: 1,
        HealthStatus.UNHEALTHY: 2,
    }

    def __init__(self) -> None:
        self._checks: dict[str, CheckFn] = {}

    def register(self, name: str, fn: CheckFn) -> None:
        self._checks[name] = fn

    def unregister(self, name: str) -> None:
        self._checks.pop(name, None)

    async def run(self) -> HealthReport:
        report = HealthReport()
        worst = HealthStatus.HEALTHY
        for name, fn in self._checks.items():
            try:
                status, detail = await fn()
            except Exception as exc:
                status = HealthStatus.UNHEALTHY
                detail = f"{type(exc).__name__}: {exc}"
            report.checks[name] = f"{status.value}: {detail}"
            if self._RANK[status] > self._RANK[worst]:
                worst = status
        report.status = worst
        return report
