"""Data models for the Testing Engine."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TestOutcome(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"
    XFAILED = "xfailed"
    XPASSED = "xpassed"


class TestCase(BaseModel):
    nodeid: str
    outcome: TestOutcome
    duration_s: float = 0.0
    file: str | None = None
    line: int | None = None
    message: str | None = None
    traceback: str | None = None


class RunRequest(BaseModel):
    """Input to `TestingEngine.run`."""

    paths: list[str] = Field(default_factory=lambda: ["."])
    keyword: str | None = None
    markers: str | None = None
    parallel: int | str | None = None      # int, "auto", or None
    coverage: bool = False
    extra_args: list[str] = Field(default_factory=list)
    cwd: str | None = None
    env: dict[str, str] = Field(default_factory=dict)
    timeout_s: float | None = None
    python: str | None = None
    # Metadata forwarded to the store.
    tags: dict[str, str] = Field(default_factory=dict)


class RunResult(BaseModel):
    run_id: str
    exit_code: int
    started_at: datetime = Field(default_factory=_now)
    finished_at: datetime | None = None
    duration_s: float = 0.0
    total: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    xfailed: int = 0
    xpassed: int = 0
    cases: list[TestCase] = Field(default_factory=list)
    command: list[str] = Field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    coverage: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def success(self) -> bool:
        return self.exit_code == 0 and self.failed == 0 and self.errors == 0

    @property
    def failures(self) -> list[TestCase]:
        return [c for c in self.cases
                if c.outcome in (TestOutcome.FAILED, TestOutcome.ERROR)]


class EngineCapabilities(BaseModel):
    pytest: bool
    xdist: bool
    asyncio: bool
    hypothesis: bool
    factory_boy: bool
    faker: bool
    responses: bool
    json_report: bool
    coverage: bool
