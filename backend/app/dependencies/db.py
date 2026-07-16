"""FastAPI DB session dependency."""
from __future__ import annotations

from collections.abc import AsyncIterator

from dependency_injector.wiring import Provide, inject
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.infrastructure.persistence.database import Database


@inject
async def get_db_session(
    database: Database = Depends(Provide[Container.database]),
) -> AsyncIterator[AsyncSession]:
    async with database.session() as session:
        yield session
