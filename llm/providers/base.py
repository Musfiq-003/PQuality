"""Provider interface (async).

Every provider implements `chat` and `chat_stream`. Providers are stateless
after construction so the gateway can share a single instance across requests.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from llm.types import ChatChunk, ChatRequest, ChatResponse, ProviderInfo


class ILLMProvider(ABC):
    info: ProviderInfo

    @abstractmethod
    async def chat(self, request: ChatRequest) -> ChatResponse: ...

    @abstractmethod
    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]: ...

    async def aclose(self) -> None:  # pragma: no cover - default no-op
        return None


# Backwards-compatible legacy interface — kept so existing imports don't break.
class LegacyProvider(ABC):
    @abstractmethod
    async def complete(self, prompt: str, *, model: str | None = None): ...

    @abstractmethod
    async def embed(self, text: str, *, model: str | None = None) -> list[float]: ...
