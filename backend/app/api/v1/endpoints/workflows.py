"""REST endpoints for reusable workflow definitions."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.db import get_db_session
from app.models.workflow import Workflow
from app.repositories.workflow import WorkflowRepository
from app.schemas.workflow import SUPPORTED_ENGINES, WorkflowCreate, WorkflowRead

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.post("", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    payload: WorkflowCreate,
    session: AsyncSession = Depends(get_db_session),
) -> WorkflowRead:
    engines = [e for e in payload.engines if e in SUPPORTED_ENGINES]
    if not engines:
        raise HTTPException(400, detail="no supported engines specified")
    repo = WorkflowRepository(session)
    if await repo.get_by_name(payload.name):
        raise HTTPException(409, detail="workflow name already exists")
    wf = Workflow(
        name=payload.name,
        description=payload.description,
        engines=engines,
        config=payload.config,
    )
    await repo.add(wf)
    await session.commit()
    return WorkflowRead.model_validate(wf)


@router.get("", response_model=list[WorkflowRead])
async def list_workflows(
    session: AsyncSession = Depends(get_db_session),
) -> list[WorkflowRead]:
    repo = WorkflowRepository(session)
    return [WorkflowRead.model_validate(w) for w in await repo.list(limit=200)]


@router.get("/{workflow_id}", response_model=WorkflowRead)
async def get_workflow(
    workflow_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> WorkflowRead:
    repo = WorkflowRepository(session)
    wf = await repo.get(workflow_id)
    if wf is None:
        raise HTTPException(404, detail="workflow not found")
    return WorkflowRead.model_validate(wf)


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    workflow_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> None:
    await WorkflowRepository(session).delete(workflow_id)
    await session.commit()
