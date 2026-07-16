"""LiteLLM provider — a locally-hosted OpenAI-compatible proxy."""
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


class LiteLLMProvider(ILLMProvider):
    info = ProviderInfo(
        name="litellm",
        supports_streaming=True,
        supports_tools=True,
    )

    def __init__(
        self,
        *,
        base_url: str = "http://localhost:4000",
        api_key: str | None = None,
        timeout: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._client = client or httpx.AsyncClient(timeout=timeout)
        self._owns_client = client is None

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self._api_key:
            h["Authorization"] = f"Bearer {self._api_key}"
        return h

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def chat(self, request: ChatRequest) -> ChatResponse:
        body = build_openai_body(request.model_copy(update={"stream": False}))
        try:
            r = await self._client.post(
                f"{self._base_url}/v1/chat/completions", headers=self._headers(), json=body
            )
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
            headers=self._headers(),
            body=body,
        ):
            yield chunk
