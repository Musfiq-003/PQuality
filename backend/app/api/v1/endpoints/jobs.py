"""REST endpoints for analysis jobs."""
from __future__ import annotations

from uuid import UUID

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.dependencies.db import get_db_session
from app.infrastructure.persistence.database import Database
from app.models.workflow import AnalysisJob, JobStatus
from app.repositories.workflow import JobRepository
from app.schemas.base import PaginatedResponse
from app.schemas.workflow import (
    SUPPORTED_ENGINES,
    AnalysisResultRead,
    EngineExecutionRead,
    JobCreate,
    JobDetail,
    JobRead,
)
from app.services.job_queue import JobQueue
from app.services.job_runner import JobRunner

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=JobRead, status_code=status.HTTP_201_CREATED)
@inject
async def create_job(
    payload: JobCreate,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_db_session),
    database: Database = Depends(Provide[Container.database]),
) -> JobRead:
    engines = [e for e in payload.engines if e in SUPPORTED_ENGINES]
    if not engines:
        raise HTTPException(400, detail="no supported engines requested")

    job = AnalysisJob(
        project=payload.project,
        target_path=payload.target_path,
        engines=engines,
        options=payload.options,
        workflow_id=payload.workflow_id,
        status=JobStatus.QUEUED.value,
    )
    await JobRepository(session).add(job)
    await session.commit()

    # Try enqueueing on Redis; fall back to in-process background execution
    # so a fresh dev environment without a running worker still works.
    try:
        from app.core.container import Container as _C  # local to avoid cycles

        redis = database  # placeholder to satisfy DI signature
        _ = redis
        c = _C()
        redis_client = c.redis_client()  # type: ignore[attr-defined]
        await JobQueue(redis_client.client).enqueue(str(job.id))
    except Exception:  # noqa: BLE001
        background.add_task(JobRunner(database).run, job.id)

    return JobRead.model_validate(job)


@router.get("", response_model=PaginatedResponse[JobRead])
async def list_jobs(
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[JobRead]:
    repo = JobRepository(session)
    items = await repo.list_recent(limit=limit, offset=offset)
    return PaginatedResponse(
        items=[JobRead.model_validate(i) for i in items],
        total=len(items),
        limit=limit,
        offset=offset,
    )


@router.get("/{job_id}", response_model=JobDetail)
async def get_job(
    job_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> JobDetail:
    job = await JobRepository(session).get_with_children(job_id)
    if job is None:
        raise HTTPException(404, detail="job not found")
    detail = JobDetail.model_validate(job)
    detail.executions = [EngineExecutionRead.model_validate(e) for e in job.executions]
    detail.results = [AnalysisResultRead.model_validate(r) for r in job.results]
    return detail


@router.post("/{job_id}/cancel", response_model=JobRead)
async def cancel_job(
    job_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> JobRead:
    job = await session.get(AnalysisJob, job_id)
    if job is None:
        raise HTTPException(404, detail="job not found")
    if job.status in (JobStatus.SUCCEEDED.value, JobStatus.FAILED.value,
                      JobStatus.CANCELLED.value):
        return JobRead.model_validate(job)
    job.status = JobStatus.CANCELLED.value
    await session.commit()
    return JobRead.model_validate(job)


@router.get("/{job_id}/report")
async def get_job_report(
    job_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    job = await JobRepository(session).get_with_children(job_id)
    if job is None:
        raise HTTPException(404, detail="job not found")
    pointer = next((r for r in job.results if r.engine == "__report__"), None)
    if pointer is None:
        raise HTTPException(404, detail="report not generated yet")
    return {
        "job_id": str(job.id),
        "report_id": pointer.report_id,
        "artifacts": pointer.data.get("artifacts", []),
    }
