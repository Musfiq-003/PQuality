"""Memory abstractions."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from typing import Any, Iterable, Protocol

from pydantic import BaseModel, Field


class MemoryItem(BaseModel):
    key: str
    value: Any
    tags: list[str] = Field(default_factory=list)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Memory(Protocol):
    async def remember(self, item: MemoryItem) -> None: ...
    async def recall(self, key: str) -> MemoryItem | None: ...
    async def search(self, *, tag: str | None = None, limit: int = 20) -> list[MemoryItem]: ...
    async def clear(self) -> None: ...


class NullMemory:
    """No-op memory for stateless agents."""

    async def remember(self, item: MemoryItem) -> None:  # noqa: D401
        return None

    async def recall(self, key: str) -> MemoryItem | None:
        return None

    async def search(self, *, tag: str | None = None, limit: int = 20) -> list[MemoryItem]:
        return []

    async def clear(self) -> None:
        return None


class BufferMemory:
    """Bounded FIFO memory with key lookup + tag search."""

    def __init__(self, max_items: int = 100) -> None:
        self._max = max_items
        self._items: deque[MemoryItem] = deque(maxlen=max_items)
        self._by_key: dict[str, MemoryItem] = {}

    async def remember(self, item: MemoryItem) -> None:
        if len(self._items) == self._max and self._items:
            evicted = self._items[0]
            self._by_key.pop(evicted.key, None)
        self._items.append(item)
        self._by_key[item.key] = item

    async def recall(self, key: str) -> MemoryItem | None:
        return self._by_key.get(key)

    async def search(self, *, tag: str | None = None, limit: int = 20) -> list[MemoryItem]:
        it: Iterable[MemoryItem] = reversed(self._items)
        if tag:
            it = (i for i in it if tag in i.tags)
        return [x for _, x in zip(range(limit), it)]

    async def clear(self) -> None:
        self._items.clear()
        self._by_key.clear()
