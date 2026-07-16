"""Intelligent AI Model Router — task intents, fallback, retry, logging.

Wraps :class:`llm.router.ModelRouter` with:

* **Intent classification** — maps a natural-language task label
  (``"simple code explanation"``, ``"unit test generation"``,
  ``"large architecture review"``, ``"specialized: audio transcribe"``,
  …) to a :class:`RoutingRequest` with the right task/complexity/kind
  hints per the product routing rules:

    simple code explanation      →  Ollama Qwen (local, code)
    unit test generation         →  Ollama Qwen (local, code)
    large architecture review    →  OpenRouter Claude / GPT (cloud)
    specialized task             →  HuggingFace (specialized)

* **Fallback** — executes against the primary choice; on failure walks
  the ranked fallback list.
* **Retry** — exponential backoff via :class:`llm.retry.RetryPolicy`.
* **Structured logging** — every routing decision and execution attempt
  goes through :mod:`llm.logging`.
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from llm.gateway import LLMGateway
from llm.retry import RetryPolicy, retry_async
from llm.router.models import (
    ModelCandidate,
    ModelKind,
    RoutingDecision,
    RoutingRequest,
    TaskType,
)
from llm.router.registry import ModelRegistry, default_registry
from llm.router.router import ModelRouter, RoutingPolicy
from llm.types import ChatRequest, ChatResponse

logger = logging.getLogger("llm.router.intelligent")


# --------------------------------------------------------------------- intents
class Intent:
    """Product-level task intents mapped from free-form task labels."""

    SIMPLE_CODE_EXPLANATION = "simple_code_explanation"
    UNIT_TEST_GENERATION = "unit_test_generation"
    CODE_GENERATION = "code_generation"
    ARCHITECTURE_REVIEW = "architecture_review"
    LARGE_CONTEXT_REASONING = "large_context_reasoning"
    SPECIALIZED = "specialized"
    EMBEDDING = "embedding"
    AUDIO = "audio"
    VISION = "vision"
    GENERAL = "general"


_INTENT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(unit\s*tests?|pytest|test\s*generation|generate\s*tests?)\b", re.I),
     Intent.UNIT_TEST_GENERATION),
    (re.compile(r"\b(architect(ure)?|design\s*review|system\s*design|codebase\s*review)\b", re.I),
     Intent.ARCHITECTURE_REVIEW),
    (re.compile(r"\b(explain|describe|walk\s*through|what\s+does).*(code|function|snippet)\b", re.I),
     Intent.SIMPLE_CODE_EXPLANATION),
    (re.compile(r"\b(explain\s+code|code\s+explanation)\b", re.I),
     Intent.SIMPLE_CODE_EXPLANATION),
    (re.compile(r"\b(refactor|implement|write\s+code|generate\s+code)\b", re.I),
     Intent.CODE_GENERATION),
    (re.compile(r"\b(embedding|vector|similarity)\b", re.I), Intent.EMBEDDING),
    (re.compile(r"\b(transcribe|speech|whisper|audio)\b", re.I), Intent.AUDIO),
    (re.compile(r"\b(image|vision|ocr|caption)\b", re.I), Intent.VISION),
    (re.compile(r"\bspecialized\b", re.I), Intent.SPECIALIZED),
]

# Intent → (task, kind preference, complexity hint, tags)
_INTENT_ROUTING: dict[str, tuple[TaskType, ModelKind | None, float, list[str]]] = {
    Intent.SIMPLE_CODE_EXPLANATION: (TaskType.CODE, ModelKind.LOCAL, 0.25, ["code"]),
    Intent.UNIT_TEST_GENERATION:    (TaskType.CODE, ModelKind.LOCAL, 0.4,  ["code"]),
    Intent.CODE_GENERATION:         (TaskType.CODE, None,            0.55, ["code"]),
    Intent.ARCHITECTURE_REVIEW:     (TaskType.REASONING, ModelKind.CLOUD, 0.85, []),
    Intent.LARGE_CONTEXT_REASONING: (TaskType.REASONING, ModelKind.CLOUD, 0.75, []),
    Intent.SPECIALIZED:             (TaskType.GENERAL, ModelKind.SPECIALIZED, 0.5, []),
    Intent.EMBEDDING:               (TaskType.EMBEDDING, ModelKind.SPECIALIZED, 0.2, ["embedding"]),
    Intent.AUDIO:                   (TaskType.AUDIO, ModelKind.SPECIALIZED, 0.4, ["audio"]),
    Intent.VISION:                  (TaskType.VISION, ModelKind.CLOUD, 0.5, []),
    Intent.GENERAL:                 (TaskType.GENERAL, None, 0.5, []),
}

# Context-size thresholds that upgrade an intent to a large-context cloud model.
LARGE_CONTEXT_THRESHOLD = 16_000


def classify_intent(task: str) -> str:
    """Best-effort intent classifier from a free-form task string."""
    if not task:
        return Intent.GENERAL
    for pat, intent in _INTENT_PATTERNS:
        if pat.search(task):
            return intent
    return Intent.GENERAL


# --------------------------------------------------------------------- request
@dataclass
class IntelligentRoutingInput:
    """User-facing router input matching the product spec."""

    task: str                        # free-form label or intent
    context_size: int = 0            # tokens
    difficulty: float = 0.5          # 0..1
    budget_usd: float | None = None  # hard ceiling per request
    max_latency_ms: float | None = None
    expected_output_tokens: int = 512
    require_tools: bool = False
    require_streaming: bool = False
    prefer_local: bool = False
    allowed_providers: list[str] | None = None
    denied_providers: list[str] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def build_routing_request(inp: IntelligentRoutingInput) -> RoutingRequest:
    """Translate a product-level input into a :class:`RoutingRequest`."""
    intent = (
        inp.task
        if inp.task in _INTENT_ROUTING
        else classify_intent(inp.task)
    )
    task_type, prefer_kind, base_complexity, tags = _INTENT_ROUTING[intent]

    # Blend caller-provided difficulty with the intent's baseline.
    complexity = max(0.0, min(1.0, (inp.difficulty + base_complexity) / 2.0))

    # Large context forces a cloud model even for "simple" intents.
    if inp.context_size >= LARGE_CONTEXT_THRESHOLD and prefer_kind == ModelKind.LOCAL:
        prefer_kind = ModelKind.CLOUD
        complexity = max(complexity, 0.7)

    return RoutingRequest(
        task=task_type,
        complexity=complexity,
        context_tokens=inp.context_size,
        expected_output_tokens=inp.expected_output_tokens,
        max_latency_ms=inp.max_latency_ms,
        max_cost_usd=inp.budget_usd,
        require_streaming=inp.require_streaming,
        require_tools=inp.require_tools,
        prefer_local=inp.prefer_local,
        prefer_kind=prefer_kind,
        allowed_providers=inp.allowed_providers,
        denied_providers=inp.denied_providers,
        required_tags=tags,
        metadata={"intent": intent, **inp.metadata},
    )


# --------------------------------------------------------------------- router
ChatFn = Callable[[str, ChatRequest], Awaitable[ChatResponse]]


class IntelligentRouter:
    """High-level router with fallback, retry, and structured logging."""

    def __init__(
        self,
        *,
        registry: ModelRegistry | None = None,
        policy: RoutingPolicy | None = None,
        retry_policy: RetryPolicy | None = None,
        max_fallbacks: int = 3,
    ) -> None:
        self.registry = registry or default_registry()
        self._router = ModelRouter(registry=self.registry, policy=policy)
        self.retry_policy = retry_policy or RetryPolicy()
        self.max_fallbacks = max_fallbacks

    # ---- selection -----------------------------------------------------
    def select(self, inp: IntelligentRoutingInput) -> RoutingDecision:
        """Return the top-ranked model plus fallbacks."""
        req = build_routing_request(inp)
        decision = self._router.route(req)
        logger.info(
            "router.decision",
            extra={
                "trace_id": inp.metadata.get("trace_id"),
                "intent": req.metadata.get("intent"),
                "task": req.task.value,
                "context_tokens": req.context_tokens,
                "complexity": req.complexity,
                "budget_usd": req.max_cost_usd,
                "max_latency_ms": req.max_latency_ms,
                "selected": decision.model,
                "provider": decision.provider,
                "kind": decision.kind.value,
                "score": decision.score,
                "estimated_cost_usd": decision.estimated_cost_usd,
                "estimated_latency_ms": decision.estimated_latency_ms,
                "fallbacks": decision.fallbacks,
                "reasons": decision.reasons,
            },
        )
        return decision

    # ---- execution -----------------------------------------------------
    async def execute(
        self,
        gateway: LLMGateway,
        inp: IntelligentRoutingInput,
        chat_request: ChatRequest,
    ) -> tuple[ChatResponse, RoutingDecision, str]:
        """Route + call the gateway with retry and fallback.

        Returns ``(response, initial_decision, model_used)``.
        """
        decision = self.select(inp)
        trace_id = inp.metadata.get("trace_id") or uuid.uuid4().hex
        candidates = [decision.model, *decision.fallbacks[: self.max_fallbacks]]
        last_exc: Exception | None = None

        for attempt_idx, model_name in enumerate(candidates):
            cand = self.registry.get(model_name)
            provider = cand.provider if cand else model_name.split("/", 1)[0]
            req = chat_request.model_copy(update={
                "model": _strip_provider_prefix(model_name, provider),
                "metadata": {**chat_request.metadata, "provider": provider,
                             "trace_id": trace_id},
            })

            started = time.perf_counter()
            try:
                async def _call() -> ChatResponse:
                    return await gateway.chat(req)

                response = await retry_async(_call, self.retry_policy)
                elapsed_ms = (time.perf_counter() - started) * 1000
                logger.info(
                    "router.execute.ok",
                    extra={
                        "trace_id": trace_id,
                        "attempt": attempt_idx,
                        "model": model_name,
                        "provider": provider,
                        "elapsed_ms": round(elapsed_ms, 2),
                    },
                )
                return response, decision, model_name
            except Exception as exc:  # noqa: BLE001
                elapsed_ms = (time.perf_counter() - started) * 1000
                logger.warning(
                    "router.execute.fallback",
                    extra={
                        "trace_id": trace_id,
                        "attempt": attempt_idx,
                        "model": model_name,
                        "provider": provider,
                        "elapsed_ms": round(elapsed_ms, 2),
                        "error": str(exc),
                    },
                )
                last_exc = exc
                continue

        assert last_exc is not None
        logger.error(
            "router.execute.exhausted",
            extra={"trace_id": trace_id, "attempts": len(candidates),
                   "error": str(last_exc)},
        )
        raise last_exc


def _strip_provider_prefix(model: str, provider: str) -> str:
    """`openrouter/openai/gpt-4o-mini` → `openai/gpt-4o-mini` when the
    gateway's routing keys off ``metadata["provider"]``."""
    prefix = f"{provider}/"
    return model[len(prefix):] if model.startswith(prefix) else model


def route(inp: IntelligentRoutingInput) -> RoutingDecision:
    """Module-level convenience for one-shot selection with the default registry."""
    return IntelligentRouter().select(inp)


__all__ = [
    "Intent",
    "IntelligentRouter",
    "IntelligentRoutingInput",
    "LARGE_CONTEXT_THRESHOLD",
    "build_routing_request",
    "classify_intent",
    "route",
]
