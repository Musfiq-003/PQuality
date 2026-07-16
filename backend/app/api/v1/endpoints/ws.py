"""WebSocket endpoint broadcasting live job progress updates.

Clients connect to ``/api/v1/ws/jobs`` and receive JSON messages of the form
``{"job_id": str, "status": str, "progress": float, "updated_at": iso8601}``.
Optional query ``?job_id=<uuid>`` filters to a single job.

Implementation is deliberately simple: a per-connection poll loop reads job
state from the database every second and emits deltas. No external pub/sub
required, so it runs in a fresh dev environment without Redis pub/sub.
"""
from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, Query
from sqlalchemy import select

from app.dependencies.db import get_db_session
from app.infrastructure.persistence.database import Database
from app.core.container import Container
from dependency_injector.wiring import Provide, inject
from app.models.workflow import AnalysisJob

router = APIRouter(tags=["ws"])


@router.websocket("/ws/jobs")
@inject
async def jobs_ws(
    websocket: WebSocket,
    job_id: str | None = Query(default=None),
    database: Database = Depends(Provide[Container.database]),
) -> None:
    await websocket.accept()
    last: dict[str, tuple[str, float]] = {}
    filter_id: UUID | None = UUID(job_id) if job_id else None

    try:
        while True:
            async with database.session_factory() as session:
                stmt = select(AnalysisJob).order_by(AnalysisJob.updated_at.desc()).limit(50)
                if filter_id is not None:
                    stmt = select(AnalysisJob).where(AnalysisJob.id == filter_id)
                jobs = list((await session.execute(stmt)).scalars().all())

            for job in jobs:
                key = str(job.id)
                current = (job.status, float(job.progress))
                if last.get(key) != current:
                    last[key] = current
                    await websocket.send_json({
                        "job_id": key,
                        "project": job.project,
                        "status": job.status,
                        "progress": float(job.progress),
                        "error": job.error,
                        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
                    })
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        return
    except Exception:  # noqa: BLE001
        try:
            await websocket.close()
        except Exception:  # noqa: BLE001
            pass
