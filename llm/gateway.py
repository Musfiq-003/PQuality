"""LLMGateway: unified interface across Ollama, OpenRouter, HuggingFace, LiteLLM.

Features
--------
- Provider registry + routing (`provider/model` shorthand or explicit provider)
- Streaming (`chat_stream` yields `ChatChunk`s)
- Retry with exponential backoff + jitter on retriable errors
- Per-call timeout (asyncio.wait_for)
- Structured logging of every call
- Automatic cost tracking via `CostCalculator`
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator

from llm.cost import CostCalculator
from llm.errors import ProviderNotFoundError, TimeoutError_
from llm.logging import log_call, log_response, log_stream_end
from llm.providers.base import ILLMProvider
from llm.retry import RetryPolicy, retry_async
from llm.types import ChatChunk, ChatRequest, ChatResponse, Usage

logger = logging.getLogger("llm.gateway")


class LLMGateway:
    def __init__(
        self,
        *,
        default_provider: str | None = None,
        retry_policy: RetryPolicy | None = None,
        request_timeout: float = 60.0,
        cost_calculator: CostCalculator | None = None,
    ) -> None:
        self._providers: dict[str, ILLMProvider] = {}
        self._default_provider = default_provider
        self._retry = retry_policy or RetryPolicy()
        self._timeout = request_timeout
        self._cost = cost_calculator or CostCalculator()

    # -- Registry ---------------------------------------------------------

    def register(self, provider: ILLMProvider) -> None:
        self._providers[provider.info.name] = provider
        if self._default_provider is None:
            self._default_provider = provider.info.name

    def get(self, name: str) -> ILLMProvider:
        provider = self._providers.get(name)
        if provider is None:
            raise ProviderNotFoundError(f"provider not registered: {name}")
        return provider

    def providers(self) -> list[str]:
        return list(self._providers)

    @property
    def cost_calculator(self) -> CostCalculator:
        return self._cost

    async def aclose(self) -> None:
        for p in self._providers.values():
            try:
                await p.aclose()
            except Exception:  # noqa: BLE001
                logger.exception("llm.provider.close_failed")

    # -- Routing ----------------------------------------------------------

    def _route(self, request: ChatRequest) -> tuple[str, str, ILLMProvider]:
        """Resolve `provider/model` shorthand and pick the provider."""
        provider_name: str | None = request.metadata.get("provider")
        model = request.model
        if provider_name is None and "/" in model:
            candidate, _, rest = model.partition("/")
            if candidate in self._providers:
                provider_name, model = candidate, rest
        if provider_name is None:
            provider_name = self._default_provider
        if provider_name is None:
            raise ProviderNotFoundError("no provider specified and no default configured")
        return provider_name, model, self.get(provider_name)

    # -- Chat -------------------------------------------------------------

    async def chat(self, request: ChatRequest) -> ChatResponse:
        provider_name, model, provider = self._route(request)
        req = request.model_copy(update={"model": model, "stream": False})
        request_id = request.metadata.get("request_id") or uuid.uuid4().hex

        async def _once() -> ChatResponse:
            return await asyncio.wait_for(provider.chat(req), timeout=self._timeout)

        started = time.perf_counter()
        with log_call(provider_name, req, request_id=request_id):
            try:
                response = await retry_async(_once, policy=self._retry, provider=provider_name)
            except asyncio.TimeoutError as exc:
                raise TimeoutError_(f"request timed out after {self._timeout}s", provider=provider_name) from exc
        response.cost = self._cost.compute(provider_name, response.model, response.usage)
        log_response(
            provider_name,
            response,
            request_id=request_id,
            duration_ms=(time.perf_counter() - started) * 1000,
        )
        return response

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        provider_name, model, provider = self._route(request)
        req = request.model_copy(update={"model": model, "stream": True})
        request_id = request.metadata.get("request_id") or uuid.uuid4().hex
        started = time.perf_counter()
        usage: Usage | None = None
        with log_call(provider_name, req, request_id=request_id):
            try:
                async for chunk in provider.chat_stream(req):
                    if chunk.usage is not None:
                        usage = chunk.usage
                    yield chunk
            finally:
                if usage is not None:
                    self._cost.compute(provider_name, req.model, usage)
                log_stream_end(
                    provider_name,
                    req.model,
                    request_id=request_id,
                    duration_ms=(time.perf_counter() - started) * 1000,
                    usage=usage,
                )
