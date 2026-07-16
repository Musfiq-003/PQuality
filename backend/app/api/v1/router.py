"""Aggregate v1 API router."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import assistant, health, jobs, stats, workflows, ws

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(workflows.router)
api_router.include_router(jobs.router)
api_router.include_router(stats.router)
api_router.include_router(assistant.router)
api_router.include_router(ws.router)
