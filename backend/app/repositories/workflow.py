"""Repositories for workflow / job persistence."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.workflow import AnalysisJob, AnalysisResult, EngineExecution, Workflow
from app.repositories.base import SQLAlchemyRepository


class WorkflowRepository(SQLAlchemyRepository[Workflow]):
    model = Workflow

    async def get_by_name(self, name: str) -> Workflow | None:
        stmt = select(Workflow).where(Workflow.name == name)
        return (await self._session.execute(stmt)).scalar_one_or_none()


class JobRepository(SQLAlchemyRepository[AnalysisJob]):
    model = AnalysisJob

    async def get_with_children(self, id: UUID) -> AnalysisJob | None:
        stmt = (
            select(AnalysisJob)
            .where(AnalysisJob.id == id)
            .options(
                selectinload(AnalysisJob.executions),
                selectinload(AnalysisJob.results),
            )
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_recent(self, *, limit: int = 50, offset: int = 0) -> list[AnalysisJob]:
        stmt = (
            select(AnalysisJob)
            .order_by(AnalysisJob.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list((await self._session.execute(stmt)).scalars().all())


class EngineExecutionRepository(SQLAlchemyRepository[EngineExecution]):
    model = EngineExecution


class AnalysisResultRepository(SQLAlchemyRepository[AnalysisResult]):
    model = AnalysisResult
