"""Data models for the Static Analysis Engine."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Finding(BaseModel):
    rule: str
    category: str            # "complexity" | "dead_code" | "imports" | "smell" | "maintainability"
    severity: Severity = Severity.LOW
    message: str
    file: str
    line: int = 0
    col: int = 0
    symbol: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ComplexityMetric(BaseModel):
    file: str
    function: str
    line: int
    cyclomatic: int
    cognitive: int = 0
    length: int = 0
    parameters: int = 0


class MaintainabilityMetric(BaseModel):
    file: str
    loc: int
    sloc: int
    comment_lines: int
    avg_complexity: float
    index: float             # 0..100, higher is better


class FileReport(BaseModel):
    file: str
    findings: list[Finding] = Field(default_factory=list)
    complexity: list[ComplexityMetric] = Field(default_factory=list)
    maintainability: MaintainabilityMetric | None = None


class AnalysisRequest(BaseModel):
    paths: list[str] = Field(..., description="Files or directories to analyze")
    exclude: list[str] = Field(default_factory=lambda: ["__pycache__", ".venv",
                                                       "venv", ".git", "build",
                                                       "dist", "node_modules"])
    # Thresholds
    max_complexity: int = 10
    max_function_length: int = 60
    max_parameters: int = 5
    max_nesting: int = 4


class AnalysisReport(BaseModel):
    run_id: str
    started_at: datetime = Field(default_factory=_now)
    finished_at: datetime | None = None
    files_analyzed: int = 0
    files: list[FileReport] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    summary: dict[str, int] = Field(default_factory=dict)
    format: str = "markdown"
    content: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
