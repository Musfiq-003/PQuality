"""Embedding backends for the RAG engine."""
from __future__ import annotations

import os
from typing import Iterable, Protocol

import httpx


class EmbedderProtocol(Protocol):
    dimension: int
    model: str

    async def embed(self, texts: Iterable[str]) -> list[list[float]]: ...


class LovableGatewayEmbedder:
    """OpenAI-compatible embeddings call against the Lovable AI Gateway.

    Defaults to `google/gemini-embedding-001` (3072 dims).
    """

    def __init__(
        self,
        model: str = "google/gemini-embedding-001",
        *,
        dimension: int = 3072,
        api_key: str | None = None,
        base_url: str = "https://ai.gateway.lovable.dev/v1",
        timeout: float = 30.0,
        batch_size: int = 64,
    ) -> None:
        self.model = model
        self.dimension = dimension
        self._api_key = api_key or os.environ.get("LOVABLE_API_KEY")
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._batch_size = batch_size

    async def embed(self, texts: Iterable[str]) -> list[list[float]]:
        items = list(texts)
        if not items:
            return []
        if not self._api_key:
            raise RuntimeError("LOVABLE_API_KEY is not set")

        vectors: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for i in range(0, len(items), self._batch_size):
                batch = items[i:i + self._batch_size]
                r = await client.post(
                    f"{self._base_url}/embeddings",
                    headers={
                        "Lovable-API-Key": self._api_key,
                        "Content-Type": "application/json",
                    },
                    json={"model": self.model, "input": batch},
                )
                r.raise_for_status()
                data = r.json()["data"]
                data.sort(key=lambda d: d.get("index", 0))
                vectors.extend(d["embedding"] for d in data)
        return vectors
