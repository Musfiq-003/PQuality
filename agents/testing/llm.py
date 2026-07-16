"""LLM client for the Testing Agent.

Tries a local Ollama model first (Qwen2.5-Coder by default) and falls back
to OpenRouter when the local endpoint is unreachable, returns an error, or
is not registered on the gateway. Presents the same async ``.chat()``
surface as :class:`llm.gateway.LLMGateway`, so it is a drop-in for the
generator/analyzer duck-typed dependency.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field

from llm.gateway import LLMGateway
from llm.providers.ollama import OllamaProvider
from llm.providers.openrouter import OpenRouterProvider
from llm.types import ChatRequest, ChatResponse

logger = logging.getLogger("agents.testing.llm")

DEFAULT_OLLAMA_MODEL = "ollama/qwen2.5-coder"
DEFAULT_OPENROUTER_MODEL = "openrouter/qwen/qwen-2.5-coder-32b-instruct"


@dataclass
class TestingLLMClient:
    """Local-first LLM client with OpenRouter fallback.

    Attributes
    ----------
    gateway:
        The underlying :class:`LLMGateway`.
    models:
        Ordered list of ``provider/model`` strings. Each is attempted in
        turn; the first successful response wins.
    """

    gateway: LLMGateway
    models: list[str] = field(default_factory=lambda: [
        DEFAULT_OLLAMA_MODEL, DEFAULT_OPENROUTER_MODEL,
    ])

    async def chat(self, request: ChatRequest) -> ChatResponse:
        last_exc: Exception | None = None
        for model in self.models:
            try:
                req = request.model_copy(update={"model": model})
                return await self.gateway.chat(req)
            except Exception as exc:  # noqa: BLE001
                logger.warning("testing.llm.fallback", extra={
                    "model": model, "error": str(exc),
                })
                last_exc = exc
                continue
        assert last_exc is not None
        raise last_exc


def build_default_gateway(
    *,
    ollama_base_url: str | None = None,
    openrouter_api_key: str | None = None,
) -> LLMGateway:
    """Build an :class:`LLMGateway` with Ollama + OpenRouter (if key present)."""
    gw = LLMGateway()
    gw.register(OllamaProvider(
        base_url=ollama_base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    ))
    key = openrouter_api_key or os.getenv("OPENROUTER_API_KEY")
    if key:
        gw.register(OpenRouterProvider(api_key=key))
    return gw


def build_testing_llm(gateway: LLMGateway | None = None) -> TestingLLMClient:
    """Build the local-first testing LLM client.

    When ``gateway`` is ``None`` a fresh one is constructed with Ollama
    (always) and OpenRouter (when ``OPENROUTER_API_KEY`` is set).
    Models with providers absent from the gateway are silently skipped.
    """
    gw = gateway or build_default_gateway()
    available = set(gw.providers())
    models: list[str] = []
    if "ollama" in available:
        models.append(DEFAULT_OLLAMA_MODEL)
    if "openrouter" in available:
        models.append(DEFAULT_OPENROUTER_MODEL)
    if not models:
        # Nothing registered — keep both so callers get a clear error.
        models = [DEFAULT_OLLAMA_MODEL, DEFAULT_OPENROUTER_MODEL]
    return TestingLLMClient(gateway=gw, models=models)
