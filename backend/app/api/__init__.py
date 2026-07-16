"""API layer. Versioned routers live in submodules (v1, v2, ...)."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.router import api_router as v1_router

API_PREFIX = "/api"

root_router = APIRouter()
root_router.include_router(v1_router, prefix="/v1")

__all__ = ["API_PREFIX", "root_router"]
