"""Task: execute an ``AnalysisJob`` via ``JobRunner``.

Exposed as a plain async function so the worker (or FastAPI background
task) can invoke it with a job id.
"""
from __future__ import annotations

from uuid import UUID

from app.core.config import get_settings
from app.infrastructure.persistence.database import Database
from app.services.job_runner import JobRunner


async def execute_job(job_id: str) -> None:
    settings = get_settings()
    db = Database(
        url=str(settings.database_url),
        pool_size=5,
        max_overflow=2,
    )
    try:
        await JobRunner(db).run(UUID(job_id))
    finally:
        await db.dispose()
