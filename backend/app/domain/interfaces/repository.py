"""Generic repository interface (Repository Pattern)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar
from uuid import UUID

T = TypeVar("T")


class IRepository(ABC, Generic[T]):
    """Abstract base repository defining the standard persistence contract."""

    @abstractmethod
    async def get(self, id: UUID) -> T | None: ...

    @abstractmethod
    async def list(self, *, limit: int = 100, offset: int = 0) -> list[T]: ...

    @abstractmethod
    async def add(self, entity: T) -> T: ...

    @abstractmethod
    async def update(self, entity: T) -> T: ...

    @abstractmethod
    async def delete(self, id: UUID) -> None: ...
