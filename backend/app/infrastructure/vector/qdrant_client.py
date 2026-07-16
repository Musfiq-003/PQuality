"""Qdrant vector database client wrapper."""
from __future__ import annotations

from qdrant_client import AsyncQdrantClient


class QdrantVectorClient:
    def __init__(self, url: str, api_key: str | None = None) -> None:
        self._client = AsyncQdrantClient(url=url, api_key=api_key)

    @property
    def client(self) -> AsyncQdrantClient:
        return self._client

    async def health(self) -> bool:
        try:
            await self._client.get_collections()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        await self._client.close()
