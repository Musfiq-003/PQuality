"""Health, liveness, and readiness endpoints."""
from __future__ import annotations

from fastapi import APIRouter, status

from app import __version__
from app.schemas.base import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def health() -> HealthResponse:
    """Basic health check."""
    return HealthResponse(status="ok", version=__version__)


@router.get("/livez", status_code=status.HTTP_200_OK, tags=["health"])
async def livez() -> dict[str, str]:
    """Liveness probe: process is up."""
    return {"status": "alive"}


@router.get("/readyz", status_code=status.HTTP_200_OK, tags=["health"])
async def readyz() -> dict[str, str]:
    """Readiness probe: hook infra checks (db/redis/qdrant) here as they land."""
    return {"status": "ready"}
