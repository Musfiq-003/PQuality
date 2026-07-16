"""AI Software Engineer Assistant endpoints.

Provides RAG index/search over per-project Qdrant collections plus an
``/assistant/context`` helper that aggregates the analysis snapshot the
frontend chat route sends to the LLM alongside the user's message.

Text generation itself happens in the frontend TSS route so the streaming
response goes straight to the browser through the Lovable AI Gateway.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.dependencies.db import get_db_session
from app.models.workflow import AnalysisJob
from app.services.assistant import get_assistant_service

router = APIRouter(prefix="/assistant", tags=["assistant"])


# ---------- schemas ------------------------------------------------------

class IndexRequest(BaseModel):
    project: str = Field(..., max_length=200)
    path: str


class IndexResponse(BaseModel):
    project: str
    collection: str
    documents_seen: int
    documents_new: int
    documents_updated: int
    documents_unchanged: int
    chunks_upserted: int


class SearchRequest(BaseModel):
    project: str
    query: str
    top_k: int = 6
    file_hint: str | None = None


class SearchHit(BaseModel):
    id: str
    document_id: str
    source: str
    score: float
    text: str


class SearchResponse(BaseModel):
    hits: list[SearchHit]


class ContextResponse(BaseModel):
    project: str
    latest_job: dict[str, Any] | None
    findings: list[dict[str, Any]]
    coverage: dict[str, Any] | None
    tests: dict[str, Any] | None


# ---------- routes -------------------------------------------------------

@router.post("/index", response_model=IndexResponse)
async def index_project(payload: IndexRequest) -> IndexResponse:
    svc = get_assistant_service()
    try:
        outcome = await svc.index_project(payload.project, payload.path)
    except FileNotFoundError as e:
        raise HTTPException(400, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, detail=f"indexing failed: {e}")
    return IndexResponse(**outcome.__dict__)


@router.post("/search", response_model=SearchResponse)
async def search(payload: SearchRequest) -> SearchResponse:
    svc = get_assistant_service()
    hits = await svc.search(
        payload.project,
        payload.query,
        top_k=payload.top_k,
        file_hint=payload.file_hint,
    )
    return SearchResponse(
        hits=[
            SearchHit(
                id=h.id,
                document_id=h.document_id,
                source=h.metadata.get("source") or h.document_id,
                score=h.score,
                text=h.text,
            )
            for h in hits
        ]
    )


@router.get("/context/{project}", response_model=ContextResponse)
async def project_context(
    project: str,
    session: AsyncSession = Depends(get_db_session),
) -> ContextResponse:
    stmt = (
        select(AnalysisJob)
        .where(AnalysisJob.project == project)
        .order_by(AnalysisJob.created_at.desc())
        .limit(1)
        .options(selectinload(AnalysisJob.results))
    )
    job = (await session.execute(stmt)).scalar_one_or_none()
    if job is None:
        return ContextResponse(project=project, latest_job=None, findings=[], coverage=None, tests=None)

    def _by(engine: str):
        return next((r for r in job.results if r.engine == engine), None)

    sec = _by("security")
    cov = _by("coverage")
    tst = _by("testing") or _by("testing_agent")

    findings: list[dict[str, Any]] = []
    if sec and isinstance(sec.data, dict):
        for f in (sec.data.get("findings") or [])[:15]:
            findings.append({
                "rule": f.get("rule") or f.get("id"),
                "severity": (f.get("severity") or "low").lower(),
                "file": f.get("file") or f.get("path"),
                "line": f.get("line"),
                "title": f.get("title") or f.get("message"),
                "scanner": f.get("scanner") or f.get("tool"),
            })

    return ContextResponse(
        project=project,
        latest_job={
            "id": str(job.id),
            "status": job.status,
            "engines": job.engines,
            "created_at": job.created_at.isoformat(),
        },
        findings=findings,
        coverage=(cov.data if cov and isinstance(cov.data, dict) else None),
        tests=(tst.data if tst and isinstance(tst.data, dict) else None),
    )
