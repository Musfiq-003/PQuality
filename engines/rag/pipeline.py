"""Indexing pipeline: parse -> chunk -> embed -> upsert.

Supports incremental indexing: unchanged documents (matching content hash
already in the vector store) are skipped; updated documents replace their
previous chunks; deleted documents can be purged via `delete()`.
"""
from __future__ import annotations

from typing import Iterable

from engines.rag.chunker import Chunker, RecursiveChunker
from engines.rag.embedder import EmbedderProtocol
from engines.rag.models import Document, IndexStats
from engines.rag.parser import ParserRegistry
from engines.rag.store import VectorStoreProtocol


class IndexingPipeline:
    def __init__(
        self,
        *,
        embedder: EmbedderProtocol,
        store: VectorStoreProtocol,
        chunker: Chunker | None = None,
        parsers: ParserRegistry | None = None,
    ) -> None:
        self.embedder = embedder
        self.store = store
        self.chunker = chunker or RecursiveChunker()
        self.parsers = parsers or ParserRegistry()

    async def index(
        self,
        documents: Iterable[Document],
        *,
        force: bool = False,
    ) -> IndexStats:
        stats = IndexStats()
        await self.store.ensure_collection(self.embedder.dimension)

        all_chunks = []
        all_texts: list[str] = []
        replaced_doc_ids: list[str] = []

        for doc in documents:
            stats.documents_seen += 1
            existing = None if force else await self.store.get_document_hash(doc.id)
            if existing == doc.hash:
                stats.documents_unchanged += 1
                continue
            if existing is None:
                stats.documents_new += 1
            else:
                stats.documents_updated += 1
                replaced_doc_ids.append(doc.id)

            chunks = self.chunker.split(doc)
            for c in chunks:
                c.metadata["__doc_hash__"] = doc.hash
                all_chunks.append(c)
                all_texts.append(c.text)

        if replaced_doc_ids:
            await self.store.delete_by_document(replaced_doc_ids)

        if all_chunks:
            vectors = await self.embedder.embed(all_texts)
            await self.store.upsert(all_chunks, vectors)
            stats.chunks_written = len(all_chunks)
            stats.embeddings_generated = len(vectors)

        return stats

    async def delete(self, document_ids: Iterable[str]) -> IndexStats:
        ids = list(document_ids)
        await self.store.delete_by_document(ids)
        return IndexStats(documents_deleted=len(ids))

    async def parse_and_index(
        self,
        payloads: Iterable[tuple[str, bytes | str, str, str]],
        *,
        force: bool = False,
    ) -> IndexStats:
        """Convenience: accept `(doc_id, raw, source, mime_type)` tuples."""
        docs = [
            self.parsers.parse(raw, source=source, doc_id=doc_id, mime_type=mime)
            for (doc_id, raw, source, mime) in payloads
        ]
        return await self.index(docs, force=force)
