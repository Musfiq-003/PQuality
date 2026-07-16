"""Core data models for the RAG engine."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


def content_hash(text: str) -> str:
    """Stable SHA-256 hash of a text blob (used for incremental indexing)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Document(BaseModel):
    """A single source document to be indexed."""

    id: str
    source: str  # file path, URL, DB row id, etc.
    text: str
    mime_type: str = "text/plain"
    metadata: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=_now)

    @property
    def hash(self) -> str:
        return content_hash(self.text)


class RetrievedChunk(BaseModel):
    """A chunk returned from the vector store during retrieval."""

    id: str
    document_id: str
    text: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class IndexStats(BaseModel):
    """Summary of an indexing run."""

    documents_seen: int = 0
    documents_new: int = 0
    documents_updated: int = 0
    documents_unchanged: int = 0
    documents_deleted: int = 0
    chunks_written: int = 0
    embeddings_generated: int = 0
