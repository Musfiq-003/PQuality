"""Structured logging helpers for LLM calls."""
from __future__ import annotations

import logging
import time
from contextlib import contextmanager

from llm.types import ChatRequest, ChatResponse, Usage

logger = logging.getLogger("llm.gateway")


@contextmanager
def log_call(provider: str, request: ChatRequest, *, request_id: str):
    start = time.perf_counter()
    logger.info(
        "llm.call.start",
        extra={
            "provider": provider,
            "model": request.model,
            "request_id": request_id,
            "stream": request.stream,
            "message_count": len(request.messages),
        },
    )
    try:
        yield
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "llm.call.error",
            extra={
                "provider": provider,
                "model": request.model,
                "request_id": request_id,
                "duration_ms": (time.perf_counter() - start) * 1000,
                "error": str(exc),
            },
        )
        raise


def log_response(provider: str, response: ChatResponse, *, request_id: str, duration_ms: float) -> None:
    logger.info(
        "llm.call.ok",
        extra={
            "provider": provider,
            "model": response.model,
            "request_id": request_id,
            "duration_ms": round(duration_ms, 2),
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
            "cost_usd": response.cost.total_usd,
        },
    )


def log_stream_end(provider: str, model: str, *, request_id: str, duration_ms: float, usage: Usage | None) -> None:
    logger.info(
        "llm.stream.ok",
        extra={
            "provider": provider,
            "model": model,
            "request_id": request_id,
            "duration_ms": round(duration_ms, 2),
            "prompt_tokens": usage.prompt_tokens if usage else None,
            "completion_tokens": usage.completion_tokens if usage else None,
        },
    )
