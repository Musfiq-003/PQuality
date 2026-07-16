"""Ollama provider (OpenAI-compatible chat endpoint)."""
from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from llm.errors import LLMError
from llm.providers._openai_compat import (
    build_openai_body,
    parse_openai_response,
    raise_for_http,
    stream_openai_sse,
    wrap_transport,
)
from llm.providers.base import ILLMProvider
from llm.types import ChatChunk, ChatRequest, ChatResponse, ProviderInfo


class OllamaProvider(ILLMProvider):
    info = ProviderInfo(
        name="ollama",
        supports_streaming=True,
        supports_tools=False,
        default_model="llama3.1",
    )

    def __init__(
        self,
        *,
        base_url: str = "http://localhost:11434",
        timeout: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.AsyncClient(timeout=timeout)
        self._owns_client = client is None

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def chat(self, request: ChatRequest) -> ChatResponse:
        body = build_openai_body(request.model_copy(update={"stream": False}))
        try:
            r = await self._client.post(f"{self._base_url}/v1/chat/completions", json=body)
            r.raise_for_status()
            return parse_openai_response(self.info.name, request.model, r.json())
        except httpx.HTTPStatusError as exc:
            raise_for_http(exc, self.info.name)
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, LLMError):
                raise
            raise wrap_transport(exc, self.info.name) from exc

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        body = build_openai_body(request.model_copy(update={"stream": True}))
        async for chunk in stream_openai_sse(
            self.info.name,
            request.model,
            self._client,
            f"{self._base_url}/v1/chat/completions",
            headers={"Content-Type": "application/json"},
            body=body,
        ):
            yield chunk
