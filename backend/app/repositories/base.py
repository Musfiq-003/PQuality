"""Base SQLAlchemy repository implementing IRepository."""
from __future__ import annotations

from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.interfaces.repository import IRepository
from app.infrastructure.persistence.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class SQLAlchemyRepository(IRepository[ModelT], Generic[ModelT]):
    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, id: UUID) -> ModelT | None:
        return await self._session.get(self.model, id)

    async def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        stmt = select(self.model).limit(limit).offset(offset)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def add(self, entity: ModelT) -> ModelT:
        self._session.add(entity)
        await self._session.flush()
        return entity

    async def update(self, entity: ModelT) -> ModelT:
        merged = await self._session.merge(entity)
        await self._session.flush()
        return merged

    async def delete(self, id: UUID) -> None:
        entity = await self.get(id)
        if entity is not None:
            await self._session.delete(entity)
            await self._session.flush()
