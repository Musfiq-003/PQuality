"""HuggingFace Inference API provider.

Uses the text-generation endpoint (not OpenAI-compatible) and adapts it
to the unified `ChatRequest` / `ChatResponse` shape.
"""
from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone

import httpx

from llm.errors import (
    AuthenticationError,
    LLMError,
)
from llm.providers._openai_compat import raise_for_http, wrap_transport
from llm.providers.base import ILLMProvider
from llm.types import (
    ChatChoice,
    ChatChunk,
    ChatRequest,
    ChatResponse,
    Message,
    ProviderInfo,
    Usage,
)


class HuggingFaceProvider(ILLMProvider):
    info = ProviderInfo(
        name="huggingface",
        supports_streaming=True,
        supports_tools=False,
    )

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api-inference.huggingface.co/models",
        timeout: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not api_key:
            raise AuthenticationError("HuggingFace API key is required", provider="huggingface")
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.AsyncClient(timeout=timeout)
        self._owns_client = client is None

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    # -- Payload assembly --------------------------------------------------

    @staticmethod
    def _to_prompt(request: ChatRequest) -> str:
        # Minimal chat template. Model-specific templates should be handled
        # via a preprocessor plugin higher up.
        lines: list[str] = []
        for m in request.messages:
            lines.append(f"[{m.role.upper()}]\n{m.content}")
        lines.append("[ASSISTANT]\n")
        return "\n\n".join(lines)

    def _params(self, request: ChatRequest) -> dict:
        params: dict = {}
        if request.max_tokens is not None:
            params["max_new_tokens"] = request.max_tokens
        if request.temperature is not None:
            params["temperature"] = request.temperature
        if request.top_p is not None:
            params["top_p"] = request.top_p
        if request.stop:
            params["stop"] = request.stop
        params.update(request.extra)
        return params

    # -- Chat --------------------------------------------------------------

    async def chat(self, request: ChatRequest) -> ChatResponse:
        body = {"inputs": self._to_prompt(request), "parameters": self._params(request)}
        try:
            r = await self._client.post(
                f"{self._base_url}/{request.model}",
                headers=self._headers(),
                json=body,
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as exc:
            raise_for_http(exc, self.info.name)
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, LLMError):
                raise
            raise wrap_transport(exc, self.info.name) from exc

        text = _extract_text(data)
        return ChatResponse(
            id=f"hf-{uuid.uuid4().hex}",
            model=request.model,
            provider=self.info.name,
            created_at=datetime.now(tz=timezone.utc),
            choices=[
                ChatChoice(
                    index=0,
                    message=Message(role="assistant", content=text),
                    finish_reason="stop",
                )
            ],
            usage=Usage(),  # HF inference doesn't return token counts by default
            raw=data if isinstance(data, dict) else {"data": data},
        )

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        body = {
            "inputs": self._to_prompt(request),
            "parameters": self._params(request),
            "stream": True,
        }
        try:
            async with self._client.stream(
                "POST",
                f"{self._base_url}/{request.model}",
                headers=self._headers(),
                json=body,
            ) as response:
                if response.status_code >= 400:
                    response.read()
                    exc = httpx.HTTPStatusError(
                        "stream error", request=response.request, response=response
                    )
                    raise_for_http(exc, self.info.name)
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    if line.startswith("data:"):
                        line = line[5:].strip()
                    try:
                        payload = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    token = payload.get("token", {}).get("text") or payload.get("generated_text", "")
                    yield ChatChunk(
                        id=f"hf-{uuid.uuid4().hex}",
                        model=request.model,
                        provider=self.info.name,
                        delta=token,
                        finish_reason="stop" if payload.get("generated_text") else None,
                        raw=payload,
                    )
        except httpx.HTTPStatusError as exc:
            raise_for_http(exc, self.info.name)
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, LLMError):
                raise
            raise wrap_transport(exc, self.info.name) from exc


def _extract_text(data) -> str:
    if isinstance(data, list) and data:
        first = data[0]
        if isinstance(first, dict):
            return first.get("generated_text", "")
    if isinstance(data, dict):
        return data.get("generated_text", "")
    return str(data)
