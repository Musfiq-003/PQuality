"""RAG Engine.

End-to-end retrieval-augmented-generation pipeline:

    Parser -> Chunker -> Embedder -> VectorStore (Qdrant)
                                        |
                                   Retriever -> PromptBuilder -> LLM

Supports incremental indexing (content-hash dedup) and semantic search.
"""
from __future__ import annotations

from engines.rag.chunker import Chunk, Chunker, RecursiveChunker
from engines.rag.embedder import EmbedderProtocol, LovableGatewayEmbedder
from engines.rag.engine import RAGEngine, RAGResponse
from engines.rag.models import Document, IndexStats, RetrievedChunk
from engines.rag.parser import (
    DocumentParser,
    MarkdownParser,
    ParserRegistry,
    TextParser,
)
from engines.rag.pipeline import IndexingPipeline
from engines.rag.retriever import Retriever
from engines.rag.store import QdrantVectorStore, VectorStoreProtocol

__all__ = [
    "Chunk",
    "Chunker",
    "Document",
    "DocumentParser",
    "EmbedderProtocol",
    "IndexingPipeline",
    "IndexStats",
    "LovableGatewayEmbedder",
    "MarkdownParser",
    "ParserRegistry",
    "QdrantVectorStore",
    "RAGEngine",
    "RAGResponse",
    "RecursiveChunker",
    "Retriever",
    "RetrievedChunk",
    "TextParser",
    "VectorStoreProtocol",
]
