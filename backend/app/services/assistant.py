"""AI Software Engineer Assistant — RAG over project code + LLM.

Wraps ``engines.rag.RAGEngine`` with per-project Qdrant collections and
exposes helpers used by the assistant API endpoints.

Design goals
------------
* Lazy — nothing is created until first use, so a fresh environment without
  Qdrant reachable still lets the rest of the app boot.
* Per-project collections — one collection per project name so indexes stay
  isolated and can be dropped independently.
* Incremental — reuses the pipeline's content-hash dedup so re-indexing an
  unchanged tree is essentially free.
"""
from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from engines.rag.chunker import RecursiveChunker
from engines.rag.embedder import LovableGatewayEmbedder
from engines.rag.engine import RAGEngine
from engines.rag.models import Document, RetrievedChunk
from engines.rag.parser import ParserRegistry
from engines.rag.pipeline import IndexingPipeline
from engines.rag.retriever import Retriever
from engines.rag.store import QdrantVectorStore
from llm.gateway import LLMGateway


CODE_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
    ".go", ".rs", ".java", ".kt", ".rb", ".php", ".cs",
    ".c", ".h", ".cc", ".cpp", ".hpp", ".swift",
    ".md", ".mdx", ".rst", ".txt",
    ".yml", ".yaml", ".toml", ".json", ".sql",
}
IGNORE_DIRS = {
    "node_modules", ".git", ".venv", "venv", "env", "__pycache__",
    "dist", "build", ".next", ".turbo", ".cache", "target",
    "coverage", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tsgo", ".idea", ".vscode",
}
MAX_FILE_BYTES = 200_000


def _collection_name(project: str) -> str:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in project.lower())
    return f"assistant__{safe or 'default'}"


@dataclass
class IndexOutcome:
    project: str
    collection: str
    documents_seen: int
    documents_new: int
    documents_updated: int
    documents_unchanged: int
    chunks_upserted: int


class AssistantService:
    """Builds RAG engines lazily per project and exposes index/search/ask."""

    def __init__(
        self,
        *,
        qdrant_url: str | None = None,
        qdrant_api_key: str | None = None,
        llm_gateway: LLMGateway | None = None,
    ) -> None:
        self._qdrant_url = qdrant_url or os.environ.get("QDRANT_URL", "http://localhost:6333")
        self._qdrant_api_key = qdrant_api_key or os.environ.get("QDRANT_API_KEY")
        self._llm = llm_gateway
        self._engines: dict[str, RAGEngine] = {}
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------ engine ---

    async def _engine_for(self, project: str) -> RAGEngine:
        async with self._lock:
            eng = self._engines.get(project)
            if eng is not None:
                return eng
            embedder = LovableGatewayEmbedder()
            store = QdrantVectorStore(
                collection=_collection_name(project),
                url=self._qdrant_url,
                api_key=self._qdrant_api_key,
            )
            pipeline = IndexingPipeline(
                embedder=embedder,
                store=store,
                chunker=RecursiveChunker(chunk_size=1200, chunk_overlap=150),
                parsers=ParserRegistry(),
            )
            retriever = Retriever(embedder=embedder, store=store, top_k=6)
            # LLM gateway is optional — assistant callers do generation themselves.
            eng = RAGEngine(
                pipeline=pipeline,
                retriever=retriever,
                llm=self._llm or LLMGateway(),
            )
            self._engines[project] = eng
            return eng

    # ------------------------------------------------------------ indexing --

    async def index_project(self, project: str, path: str) -> IndexOutcome:
        root = Path(path).expanduser().resolve()
        if not root.exists():
            raise FileNotFoundError(f"path not found: {root}")

        docs = list(self._walk_documents(root))
        engine = await self._engine_for(project)
        stats = await engine.index(docs)
        return IndexOutcome(
            project=project,
            collection=_collection_name(project),
            documents_seen=stats.documents_seen,
            documents_new=stats.documents_new,
            documents_updated=stats.documents_updated,
            documents_unchanged=stats.documents_unchanged,
            chunks_upserted=getattr(stats, "chunks_upserted", 0),
        )

    def _walk_documents(self, root: Path) -> Iterable[Document]:
        for p in root.rglob("*"):
            if p.is_dir():
                if p.name in IGNORE_DIRS:
                    # skip whole tree by yielding nothing; rglob still descends,
                    # but we filter files below.
                    continue
                continue
            if any(part in IGNORE_DIRS for part in p.parts):
                continue
            if p.suffix.lower() not in CODE_EXTENSIONS:
                continue
            try:
                if p.stat().st_size > MAX_FILE_BYTES:
                    continue
                text = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if not text.strip():
                continue
            rel = str(p.relative_to(root))
            yield Document(
                id=f"{root.name}:{rel}",
                source=rel,
                text=text,
                mime_type="text/plain",
                metadata={"project": root.name, "path": rel, "ext": p.suffix.lower()},
            )

    # ------------------------------------------------------------ search ---

    async def search(
        self,
        project: str,
        query: str,
        *,
        top_k: int = 6,
        file_hint: str | None = None,
    ) -> list[RetrievedChunk]:
        engine = await self._engine_for(project)
        filters: dict | None = None
        # Bias retrieval to a specific file if the caller pins one.
        if file_hint:
            filters = {"path": file_hint}
        try:
            hits = await engine.search(query, top_k=top_k, filters=filters)
        except Exception:
            # Filter unsupported or collection missing — fall back to plain search.
            hits = []
            try:
                hits = await engine.search(query, top_k=top_k)
            except Exception:
                return []
        return hits


# Singleton — reused across requests.
_service: AssistantService | None = None


def get_assistant_service() -> AssistantService:
    global _service
    if _service is None:
        _service = AssistantService()
    return _service
