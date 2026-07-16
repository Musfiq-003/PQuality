"""High-level RAG orchestrator: retrieval -> prompt -> LLM."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from engines.rag.models import Document, IndexStats, RetrievedChunk
from engines.rag.pipeline import IndexingPipeline
from engines.rag.retriever import Retriever
from llm.gateway import LLMGateway
from llm.prompts import PromptBuilder
from llm.types import ChatRequest, Message


class RAGResponse(BaseModel):
    answer: str
    sources: list[RetrievedChunk] = Field(default_factory=list)
    prompt_markdown: str
    usage: dict[str, Any] = Field(default_factory=dict)


class RAGEngine:
    """Wires the indexing pipeline, retriever, prompt builder, and LLM.

    * `index(...)` / `delete(...)` — incremental indexing.
    * `search(...)` — pure semantic search (no LLM call).
    * `ask(...)` — end-to-end RAG: retrieve + prompt + generate.
    """

    DEFAULT_SYSTEM = (
        "You are a helpful assistant. Answer the user's question using only "
        "the provided context. If the answer is not in the context, say you "
        "don't know. Cite sources as [1], [2], … matching the context blocks."
    )

    def __init__(
        self,
        *,
        pipeline: IndexingPipeline,
        retriever: Retriever,
        llm: LLMGateway,
        model: str = "google/gemini-3-flash-preview",
        system_prompt: str | None = None,
    ) -> None:
        self.pipeline = pipeline
        self.retriever = retriever
        self.llm = llm
        self.model = model
        self.system_prompt = system_prompt or self.DEFAULT_SYSTEM

    # ------------------------------------------------------------- indexing
    async def index(self, documents, *, force: bool = False) -> IndexStats:
        return await self.pipeline.index(documents, force=force)

    async def delete(self, document_ids) -> IndexStats:
        return await self.pipeline.delete(document_ids)

    # ------------------------------------------------------------- retrieval
    async def search(
        self, query: str, *, top_k: int | None = None,
        filters: dict | None = None,
    ) -> list[RetrievedChunk]:
        return await self.retriever.retrieve(query, top_k=top_k, filters=filters)

    # ------------------------------------------------------------- generation
    async def ask(
        self,
        query: str,
        *,
        top_k: int | None = None,
        filters: dict | None = None,
        temperature: float = 0.2,
    ) -> RAGResponse:
        hits = await self.search(query, top_k=top_k, filters=filters)

        builder = (
            PromptBuilder(template_id="rag.default", version="1")
            .system(self.system_prompt)
            .user(query)
        )
        for i, h in enumerate(hits, start=1):
            source = h.metadata.get("source") or h.document_id
            builder.add_context(h.text, source=f"[{i}] {source}", score=h.score)
        rendered = builder.build()

        messages = [Message(role=m["role"], content=m["content"])
                    for m in rendered.messages]
        response = await self.llm.chat(ChatRequest(
            model=self.model, messages=messages, temperature=temperature,
        ))

        answer = ""
        usage: dict[str, Any] = {}
        if response.choices:
            answer = response.choices[0].message.content or ""
        if response.usage is not None:
            usage = response.usage.model_dump() \
                if hasattr(response.usage, "model_dump") else dict(response.usage)

        return RAGResponse(
            answer=answer,
            sources=hits,
            prompt_markdown=rendered.markdown,
            usage=usage,
        )
