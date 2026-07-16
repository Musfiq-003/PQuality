"""Chunking strategies."""
from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field

from engines.rag.models import Document


class Chunk(BaseModel):
    """A slice of a document ready for embedding."""

    id: str
    document_id: str
    index: int
    text: str
    metadata: dict = Field(default_factory=dict)


class Chunker(Protocol):
    def split(self, document: Document) -> list[Chunk]: ...


class RecursiveChunker:
    """Recursive character-based splitter with soft boundaries and overlap.

    Prefers to break on paragraph -> sentence -> word -> character order,
    keeping chunks under `chunk_size` characters with `chunk_overlap`
    characters carried over between adjacent chunks for context continuity.
    """

    def __init__(
        self,
        chunk_size: int = 1200,
        chunk_overlap: int = 150,
        separators: list[str] | None = None,
    ) -> None:
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be < chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators or ["\n\n", "\n", ". ", " ", ""]

    def split(self, document: Document) -> list[Chunk]:
        pieces = self._split_text(document.text)
        chunks: list[Chunk] = []
        for i, piece in enumerate(pieces):
            chunks.append(Chunk(
                id=f"{document.id}:{i}",
                document_id=document.id,
                index=i,
                text=piece,
                metadata={
                    **document.metadata,
                    "source": document.source,
                    "mime_type": document.mime_type,
                    "chunk_index": i,
                },
            ))
        return chunks

    # ---- internals ----
    def _split_text(self, text: str) -> list[str]:
        if len(text) <= self.chunk_size:
            return [text.strip()] if text.strip() else []
        segments = self._recursive(text, self.separators)
        return self._merge(segments)

    def _recursive(self, text: str, seps: list[str]) -> list[str]:
        if not seps:
            return [text[i:i + self.chunk_size]
                    for i in range(0, len(text), self.chunk_size)]
        sep, rest = seps[0], seps[1:]
        parts = text.split(sep) if sep else list(text)
        out: list[str] = []
        for p in parts:
            if len(p) <= self.chunk_size:
                out.append(p)
            else:
                out.extend(self._recursive(p, rest))
        return out

    def _merge(self, segments: list[str]) -> list[str]:
        merged: list[str] = []
        buf = ""
        for seg in segments:
            if not seg:
                continue
            candidate = (buf + " " + seg).strip() if buf else seg
            if len(candidate) <= self.chunk_size:
                buf = candidate
                continue
            if buf:
                merged.append(buf.strip())
                # Carry overlap tail into next buffer.
                buf = (buf[-self.chunk_overlap:] + " " + seg).strip() \
                    if self.chunk_overlap else seg
            else:
                buf = seg
        if buf.strip():
            merged.append(buf.strip())
        return [m for m in merged if m]
