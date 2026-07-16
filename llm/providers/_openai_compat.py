"""Shared HTTP helpers for OpenAI-compatible chat providers.

Ollama, OpenRouter, LiteLLM all expose the OpenAI /chat/completions shape.
"""
from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Any

import httpx

from llm.errors import (
    AuthenticationError,
    BadRequestError,
    LLMError,
    ProviderUnavailableError,
    RateLimitError,
    TimeoutError_,
    UnknownError,
)
from llm.types import (
    ChatChoice,
    ChatChunk,
    ChatRequest,
    ChatResponse,
    Message,
    Usage,
)


def build_openai_body(request: ChatRequest) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": request.model,
        "messages": [
            {k: v for k, v in m.model_dump().items() if v is not None} for m in request.messages
        ],
        "stream": request.stream,
    }
    if request.temperature is not None:
        body["temperature"] = request.temperature
    if request.top_p is not None:
        body["top_p"] = request.top_p
    if request.max_tokens is not None:
        body["max_tokens"] = request.max_tokens
    if request.stop:
        body["stop"] = request.stop
    if request.tools:
        body["tools"] = [t.model_dump() for t in request.tools]
    body.update(request.extra)
    return body


def raise_for_http(exc: httpx.HTTPStatusError, provider: str) -> None:
    status = exc.response.status_code
    message = _safe_text(exc.response)
    if status in (401, 403):
        raise AuthenticationError(message, provider=provider, status_code=status) from exc
    if status == 429:
        raise RateLimitError(message, provider=provider, status_code=status) from exc
    if 400 <= status < 500:
        raise BadRequestError(message, provider=provider, status_code=status) from exc
    if 500 <= status < 600:
        raise ProviderUnavailableError(message, provider=provider, status_code=status) from exc
    raise UnknownError(message, provider=provider, status_code=status) from exc


def wrap_transport(exc: Exception, provider: str) -> LLMError:
    if isinstance(exc, httpx.TimeoutException):
        return TimeoutError_(str(exc), provider=provider)
    if isinstance(exc, httpx.TransportError):
        return ProviderUnavailableError(str(exc), provider=provider)
    return UnknownError(str(exc), provider=provider)


def _safe_text(response: httpx.Response) -> str:
    try:
        return response.text[:2000]
    except Exception:  # noqa: BLE001
        return f"HTTP {response.status_code}"


def parse_openai_response(
    provider: str, model: str, data: dict[str, Any]
) -> ChatResponse:
    choices: list[ChatChoice] = []
    for i, choice in enumerate(data.get("choices") or []):
        msg = choice.get("message") or {}
        choices.append(
            ChatChoice(
                index=choice.get("index", i),
                message=Message(
                    role=msg.get("role", "assistant"),
                    content=msg.get("content") or "",
                ),
                finish_reason=choice.get("finish_reason"),
            )
        )
    usage_data = data.get("usage") or {}
    return ChatResponse(
        id=data.get("id") or f"chatcmpl-{uuid.uuid4().hex}",
        model=data.get("model") or model,
        provider=provider,
        created_at=datetime.now(tz=timezone.utc),
        choices=choices,
        usage=Usage(
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
        ),
        raw=data,
    )


async def stream_openai_sse(
    provider: str,
    model: str,
    client: httpx.AsyncClient,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any],
) -> AsyncIterator[ChatChunk]:
    try:
        async with client.stream("POST", url, headers=headers, json=body) as response:
            if response.status_code >= 400:
                response.read()
                exc = httpx.HTTPStatusError(
                    "stream error", request=response.request, response=response
                )
                raise_for_http(exc, provider)
            async for raw_line in response.aiter_lines():
                if not raw_line:
                    continue
                if raw_line.startswith("data:"):
                    raw_line = raw_line[5:].strip()
                if raw_line == "[DONE]":
                    return
                try:
                    payload = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue
                choices = payload.get("choices") or []
                if not choices:
                    usage = payload.get("usage")
                    if usage:
                        yield ChatChunk(
                            id=payload.get("id", ""),
                            model=payload.get("model", model),
                            provider=provider,
                            usage=Usage(**{k: usage.get(k, 0) for k in Usage.model_fields}),
                            raw=payload,
                        )
                    continue
                first = choices[0]
                delta = (first.get("delta") or {}).get("content") or ""
                yield ChatChunk(
                    id=payload.get("id", ""),
                    model=payload.get("model", model),
                    provider=provider,
                    delta=delta,
                    finish_reason=first.get("finish_reason"),
                    raw=payload,
                )
    except httpx.HTTPStatusError as exc:
        raise_for_http(exc, provider)
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, LLMError):
            raise
        raise wrap_transport(exc, provider) from exc
