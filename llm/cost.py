"""Cost tracking: per-model USD pricing tables + Cost calculator.

Prices are per 1M tokens. Missing models default to 0 (untracked) and log
a warning so hosts can extend `PRICING` at runtime.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from threading import Lock

from llm.types import Cost, Usage

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ModelPricing:
    input_per_1m: float
    output_per_1m: float
    currency: str = "USD"


# Extend at runtime via CostCalculator.set(provider, model, pricing).
PRICING: dict[tuple[str, str], ModelPricing] = {
    # OpenRouter-hosted popular models (indicative — override with live prices in prod).
    ("openrouter", "openai/gpt-4o-mini"): ModelPricing(0.15, 0.60),
    ("openrouter", "openai/gpt-4o"): ModelPricing(2.50, 10.00),
    ("openrouter", "anthropic/claude-3.5-sonnet"): ModelPricing(3.00, 15.00),
    ("openrouter", "meta-llama/llama-3.1-70b-instruct"): ModelPricing(0.35, 0.40),
    # LiteLLM / HuggingFace / Ollama commonly proxy or self-host: 0 by default.
}


class CostCalculator:
    def __init__(self) -> None:
        self._lock = Lock()
        self._prices: dict[tuple[str, str], ModelPricing] = dict(PRICING)
        self._totals: dict[str, float] = {}

    def set(self, provider: str, model: str, pricing: ModelPricing) -> None:
        with self._lock:
            self._prices[(provider, model)] = pricing

    def price_for(self, provider: str, model: str) -> ModelPricing | None:
        return self._prices.get((provider, model))

    def compute(self, provider: str, model: str, usage: Usage) -> Cost:
        pricing = self.price_for(provider, model)
        if pricing is None:
            logger.debug("llm.cost.unknown_model provider=%s model=%s", provider, model)
            return Cost()
        input_usd = usage.prompt_tokens * pricing.input_per_1m / 1_000_000
        output_usd = usage.completion_tokens * pricing.output_per_1m / 1_000_000
        total = input_usd + output_usd
        with self._lock:
            self._totals[provider] = self._totals.get(provider, 0.0) + total
        return Cost(
            input_usd=round(input_usd, 8),
            output_usd=round(output_usd, 8),
            total_usd=round(total, 8),
            currency=pricing.currency,
        )

    def totals(self) -> dict[str, float]:
        with self._lock:
            return dict(self._totals)

    def reset(self) -> None:
        with self._lock:
            self._totals.clear()
