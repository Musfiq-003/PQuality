"""Semantic-search retriever."""
from __future__ import annotations

from engines.rag.embedder import EmbedderProtocol
from engines.rag.models import RetrievedChunk
from engines.rag.store import VectorStoreProtocol


class Retriever:
    def __init__(
        self,
        *,
        embedder: EmbedderProtocol,
        store: VectorStoreProtocol,
        top_k: int = 5,
        score_threshold: float | None = None,
    ) -> None:
        self.embedder = embedder
        self.store = store
        self.top_k = top_k
        self.score_threshold = score_threshold

    async def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        filters: dict | None = None,
    ) -> list[RetrievedChunk]:
        [vector] = await self.embedder.embed([query])
        hits = await self.store.search(
            vector, top_k=top_k or self.top_k, filters=filters,
        )
        if self.score_threshold is not None:
            hits = [h for h in hits if h.score >= self.score_threshold]
        return hits
