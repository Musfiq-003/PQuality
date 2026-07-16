"""Vector store abstraction with a Qdrant implementation."""
from __future__ import annotations

from typing import Iterable, Protocol

from engines.rag.chunker import Chunk
from engines.rag.models import RetrievedChunk


class VectorStoreProtocol(Protocol):
    async def ensure_collection(self, dimension: int) -> None: ...
    async def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...
    async def delete_by_document(self, document_ids: Iterable[str]) -> None: ...
    async def search(
        self, query_vector: list[float], *, top_k: int = 5,
        filters: dict | None = None,
    ) -> list[RetrievedChunk]: ...
    async def get_document_hash(self, document_id: str) -> str | None: ...


class QdrantVectorStore:
    """Qdrant-backed vector store.

    Lazily imports `qdrant-client` so the rest of the engine works without
    Qdrant installed. Each chunk is stored as a single point; the payload
    keeps the parent document id, content hash, chunk text, and metadata.
    """

    def __init__(
        self,
        collection: str,
        *,
        url: str | None = None,
        api_key: str | None = None,
        client: object | None = None,
        distance: str = "COSINE",
    ) -> None:
        self.collection = collection
        self._url = url
        self._api_key = api_key
        self._distance = distance
        self._client = client
        self._client_kind: str | None = None  # "async" or "sync"

    # ---------------------------------------------------------------- client
    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            from qdrant_client import AsyncQdrantClient  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(
                "qdrant-client is required. `pip install qdrant-client`."
            ) from e
        self._client = AsyncQdrantClient(url=self._url, api_key=self._api_key)
        self._client_kind = "async"
        return self._client

    async def _maybe_await(self, value):
        import inspect
        if inspect.isawaitable(value):
            return await value
        return value

    # -------------------------------------------------------------- lifecycle
    async def ensure_collection(self, dimension: int) -> None:
        from qdrant_client.http import models as qm  # type: ignore
        client = self._get_client()
        exists = await self._maybe_await(client.collection_exists(self.collection))
        if not exists:
            await self._maybe_await(client.create_collection(
                collection_name=self.collection,
                vectors_config=qm.VectorParams(
                    size=dimension,
                    distance=getattr(qm.Distance, self._distance),
                ),
            ))
            # Index the frequently-filtered fields.
            for field, schema in (
                ("document_id", qm.PayloadSchemaType.KEYWORD),
                ("content_hash", qm.PayloadSchemaType.KEYWORD),
            ):
                await self._maybe_await(client.create_payload_index(
                    collection_name=self.collection,
                    field_name=field,
                    field_schema=schema,
                ))

    # -------------------------------------------------------------------- io
    async def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        if not chunks:
            return
        from qdrant_client.http import models as qm  # type: ignore
        import uuid

        client = self._get_client()
        points = []
        for chunk, vec in zip(chunks, vectors):
            payload = {
                "document_id": chunk.document_id,
                "chunk_id": chunk.id,
                "chunk_index": chunk.index,
                "text": chunk.text,
                "content_hash": chunk.metadata.get("__doc_hash__"),
                "metadata": {k: v for k, v in chunk.metadata.items()
                             if not k.startswith("__")},
            }
            # Deterministic UUIDv5 from chunk.id → stable across re-indexes.
            point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, chunk.id))
            points.append(qm.PointStruct(id=point_id, vector=vec, payload=payload))
        await self._maybe_await(client.upsert(
            collection_name=self.collection, points=points,
        ))

    async def delete_by_document(self, document_ids: Iterable[str]) -> None:
        ids = list(document_ids)
        if not ids:
            return
        from qdrant_client.http import models as qm  # type: ignore
        client = self._get_client()
        await self._maybe_await(client.delete(
            collection_name=self.collection,
            points_selector=qm.FilterSelector(filter=qm.Filter(
                must=[qm.FieldCondition(
                    key="document_id",
                    match=qm.MatchAny(any=ids),
                )],
            )),
        ))

    async def search(
        self, query_vector: list[float], *, top_k: int = 5,
        filters: dict | None = None,
    ) -> list[RetrievedChunk]:
        from qdrant_client.http import models as qm  # type: ignore
        client = self._get_client()

        qfilter = None
        if filters:
            conditions = [
                qm.FieldCondition(key=k, match=qm.MatchValue(value=v))
                for k, v in filters.items()
            ]
            qfilter = qm.Filter(must=conditions)

        hits = await self._maybe_await(client.search(
            collection_name=self.collection,
            query_vector=query_vector,
            limit=top_k,
            query_filter=qfilter,
            with_payload=True,
        ))
        results: list[RetrievedChunk] = []
        for h in hits:
            payload = getattr(h, "payload", {}) or {}
            results.append(RetrievedChunk(
                id=str(payload.get("chunk_id", h.id)),
                document_id=str(payload.get("document_id", "")),
                text=str(payload.get("text", "")),
                score=float(getattr(h, "score", 0.0)),
                metadata=dict(payload.get("metadata") or {}),
            ))
        return results

    async def get_document_hash(self, document_id: str) -> str | None:
        from qdrant_client.http import models as qm  # type: ignore
        client = self._get_client()
        res, _ = await self._maybe_await(client.scroll(
            collection_name=self.collection,
            scroll_filter=qm.Filter(must=[
                qm.FieldCondition(key="document_id",
                                  match=qm.MatchValue(value=document_id)),
            ]),
            limit=1,
            with_payload=["content_hash"],
        ))
        if not res:
            return None
        return (res[0].payload or {}).get("content_hash")
