"""OpenRouter provider (OpenAI-compatible)."""
from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from llm.errors import AuthenticationError, LLMError
from llm.providers._openai_compat import (
    build_openai_body,
    parse_openai_response,
    raise_for_http,
    stream_openai_sse,
    wrap_transport,
)
from llm.providers.base import ILLMProvider
from llm.types import ChatChunk, ChatRequest, ChatResponse, ProviderInfo


class OpenRouterProvider(ILLMProvider):
    info = ProviderInfo(
        name="openrouter",
        supports_streaming=True,
        supports_tools=True,
        default_model="openai/gpt-4o-mini",
    )

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://openrouter.ai/api/v1",
        timeout: float = 60.0,
        http_referer: str | None = None,
        app_title: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not api_key:
            raise AuthenticationError("OpenRouter API key is required", provider="openrouter")
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.AsyncClient(timeout=timeout)
        self._owns_client = client is None
        self._extra_headers: dict[str, str] = {}
        if http_referer:
            self._extra_headers["HTTP-Referer"] = http_referer
        if app_title:
            self._extra_headers["X-Title"] = app_title

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            **self._extra_headers,
        }

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def chat(self, request: ChatRequest) -> ChatResponse:
        body = build_openai_body(request.model_copy(update={"stream": False}))
        try:
            r = await self._client.post(
                f"{self._base_url}/chat/completions", headers=self._headers(), json=body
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
            f"{self._base_url}/chat/completions",
            headers=self._headers(),
            body=body,
        ):
            yield chunk
