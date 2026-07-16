"""Data models for the Testing Agent."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TestingTaskKind(str, Enum):
    RUN = "run"
    GENERATE = "generate"
    ANALYZE = "analyze"
    REPORT = "report"


class TestOutcome(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"
    XFAILED = "xfailed"
    XPASSED = "xpassed"


class ReportFormat(str, Enum):
    JSON = "json"
    MARKDOWN = "markdown"
    JUNIT = "junit"


class TestingTask(BaseModel):
    """Input for `TestingAgent`. `input` on the outer `agents.Task` should
    be a `TestingTask` instance (or dict). Field usage depends on `kind`.
    """

    kind: TestingTaskKind = TestingTaskKind.RUN

    # ---- RUN ----
    paths: list[str] = Field(default_factory=list)
    keyword: str | None = None
    markers: str | None = None
    pytest_args: list[str] = Field(default_factory=list)
    parallel: int | None = None            # -n <N> via pytest-xdist (None = auto off)
    coverage: bool = False
    cwd: str | None = None
    env: dict[str, str] = Field(default_factory=dict)

    # ---- GENERATE ----
    source_path: str | None = None
    output_path: str | None = None
    framework: str = "pytest"
    style: str = "unit"                    # "unit" | "integration" | "property"

    # ---- ANALYZE ----
    failures: list["FailureRecord"] = Field(default_factory=list)

    # ---- REPORT ----
    report_format: ReportFormat = ReportFormat.MARKDOWN
    run_result: "TestRunResult | None" = None


class FailureRecord(BaseModel):
    """One failing test case."""

    nodeid: str
    outcome: TestOutcome = TestOutcome.FAILED
    duration_s: float = 0.0
    message: str | None = None
    traceback: str | None = None
    file: str | None = None
    line: int | None = None


class TestRunResult(BaseModel):
    """Aggregated outcome of a single `pytest` invocation."""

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
    failures: list[FailureRecord] = Field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    command: list[str] = Field(default_factory=list)
    coverage: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def success(self) -> bool:
        return self.exit_code == 0 and self.failed == 0 and self.errors == 0


class TestingReport(BaseModel):
    format: ReportFormat
    content: str
    run_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class GeneratedTest(BaseModel):
    """A single LLM-produced test module."""

    source_path: str
    output_path: str | None = None
    framework: str = "pytest"
    style: str = "unit"
    code: str
    model: str | None = None
    created_at: datetime = Field(default_factory=_now)
    metadata: dict[str, Any] = Field(default_factory=dict)


TestingTask.model_rebuild()

