"""Data models for the Report Engine."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ReportFormat(str, Enum):
    HTML = "html"
    MARKDOWN = "markdown"
    JSON = "json"
    PDF = "pdf"


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ChartType(str, Enum):
    BAR = "bar"
    LINE = "line"
    PIE = "pie"


# ---------- Section payloads ----------

class CoverageFile(BaseModel):
    path: str
    lines_total: int
    lines_covered: int

    @property
    def percent(self) -> float:
        return 100.0 * self.lines_covered / self.lines_total if self.lines_total else 0.0


class CoverageData(BaseModel):
    percent: float = Field(ge=0.0, le=100.0)
    lines_total: int = 0
    lines_covered: int = 0
    branches_total: int = 0
    branches_covered: int = 0
    files: list[CoverageFile] = Field(default_factory=list)


class SecurityFinding(BaseModel):
    id: str
    title: str
    severity: Severity
    file: str | None = None
    line: int | None = None
    description: str = ""


class SecurityData(BaseModel):
    findings: list[SecurityFinding] = Field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out = {s.value: 0 for s in Severity}
        for f in self.findings:
            out[f.severity.value] += 1
        return out


class PerformanceSample(BaseModel):
    label: str
    p50_ms: float
    p95_ms: float
    p99_ms: float
    throughput_rps: float | None = None


class PerformanceData(BaseModel):
    samples: list[PerformanceSample] = Field(default_factory=list)
    slo_p95_ms: float | None = None

    def worst_p95(self) -> PerformanceSample | None:
        return max(self.samples, key=lambda s: s.p95_ms, default=None)


# ---------- Charts & Sections ----------

class ChartSpec(BaseModel):
    id: str
    title: str
    type: ChartType
    labels: list[str]
    series: list[float]
    unit: str = ""


class ReportSection(BaseModel):
    id: str
    title: str
    body_markdown: str = ""
    charts: list[ChartSpec] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)


# ---------- Report request / result ----------

class ReportRequest(BaseModel):
    project: str
    title: str = "Quality Report"
    formats: list[ReportFormat] = Field(default_factory=lambda: [ReportFormat.HTML])
    coverage: CoverageData | None = None
    security: SecurityData | None = None
    performance: PerformanceData | None = None
    extra_sections: list[ReportSection] = Field(default_factory=list)
    ai_summary: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReportArtifact(BaseModel):
    format: ReportFormat
    filename: str
    mime_type: str
    content: str | None = None   # for text formats
    content_b64: str | None = None  # for binary (PDF)
    size_bytes: int = 0


class Report(BaseModel):
    id: str
    project: str
    title: str
    generated_at: datetime = Field(default_factory=_now)
    summary_markdown: str = ""
    sections: list[ReportSection] = Field(default_factory=list)
    artifacts: list[ReportArtifact] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def artifact(self, fmt: ReportFormat) -> ReportArtifact | None:
        return next((a for a in self.artifacts if a.format == fmt), None)
