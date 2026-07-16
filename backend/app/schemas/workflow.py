"""Request / response schemas for workflows and analysis jobs."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.base import AppBaseModel

SUPPORTED_ENGINES = (
    "scanner",
    "ast_parser",
    "static_analysis",
    "security",
    "testing",
    "testing_agent",

    "coverage",
    "mutation",
    "performance",
    "python_quality",
)


# ---------- Workflow ----------

class WorkflowCreate(AppBaseModel):
    name: str = Field(..., max_length=200)
    description: str | None = None
    engines: list[str] = Field(default_factory=list)
    config: dict = Field(default_factory=dict)


class WorkflowRead(AppBaseModel):
    id: UUID
    name: str
    description: str | None = None
    engines: list[str]
    config: dict
    created_at: datetime
    updated_at: datetime


# ---------- Jobs ----------

class JobCreate(AppBaseModel):
    project: str = Field(..., max_length=200)
    target_path: str
    engines: list[str] = Field(default_factory=lambda: list(SUPPORTED_ENGINES))
    options: dict = Field(default_factory=dict)
    workflow_id: UUID | None = None


class EngineExecutionRead(AppBaseModel):
    id: UUID
    engine: str
    status: str
    attempts: int
    duration_ms: float | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error: str | None = None
    metrics: dict


class AnalysisResultRead(AppBaseModel):
    id: UUID
    engine: str
    summary: str
    findings_count: int
    severity_counts: dict
    data: dict
    report_id: str | None = None


class JobRead(AppBaseModel):
    id: UUID
    workflow_id: UUID | None
    project: str
    target_path: str
    engines: list[str]
    options: dict
    status: str
    progress: float
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None
    run_id: str | None
    created_at: datetime
    updated_at: datetime


class JobDetail(JobRead):
    executions: list[EngineExecutionRead] = Field(default_factory=list)
    results: list[AnalysisResultRead] = Field(default_factory=list)
