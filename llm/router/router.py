"""Scoring-based AI model router."""
from __future__ import annotations

from dataclasses import dataclass

from llm.router.models import (
    ModelCandidate,
    ModelKind,
    RoutingDecision,
    RoutingRequest,
    TaskType,
)
from llm.router.registry import ModelRegistry, default_registry


@dataclass
class RoutingPolicy:
    """Weights for the multi-criteria scoring function.

    Each weight applies to a component score in [0, 1]. Larger weight
    == the router cares more about that dimension. Weights do not need
    to sum to 1; the final score is a weighted average.
    """

    quality: float = 1.0
    cost: float = 1.0
    latency: float = 0.75
    task_match: float = 1.5
    kind_preference: float = 0.5
    complexity_fit: float = 1.0


class RoutingError(Exception):
    """Raised when no candidate can satisfy the routing request."""


class ModelRouter:
    """Selects the best `ModelCandidate` for a `RoutingRequest`."""

    def __init__(
        self,
        registry: ModelRegistry | None = None,
        policy: RoutingPolicy | None = None,
    ) -> None:
        self.registry = registry or default_registry()
        self.policy = policy or RoutingPolicy()

    # ------------------------------------------------------------------ public
    def route(self, request: RoutingRequest) -> RoutingDecision:
        candidates = self._filter(request)
        if not candidates:
            raise RoutingError("No model candidate satisfies the hard constraints.")

        scored: list[tuple[float, list[str], ModelCandidate, float, float]] = []
        for cand in candidates:
            cost = self._estimate_cost(cand, request)
            latency = self._estimate_latency(cand, request)
            score, reasons = self._score(cand, request, cost, latency)
            scored.append((score, reasons, cand, cost, latency))

        scored.sort(key=lambda x: x[0], reverse=True)
        best_score, best_reasons, best, best_cost, best_latency = scored[0]
        fallbacks = [c.name for _, _, c, _, _ in scored[1:4]]

        return RoutingDecision(
            model=best.name,
            provider=best.provider,
            kind=best.kind,
            score=round(best_score, 4),
            estimated_cost_usd=round(best_cost, 6),
            estimated_latency_ms=round(best_latency, 2),
            reasons=best_reasons,
            fallbacks=fallbacks,
            candidate=best,
        )

    # --------------------------------------------------------------- filtering
    def _filter(self, req: RoutingRequest) -> list[ModelCandidate]:
        out: list[ModelCandidate] = []
        needed_context = req.context_tokens + req.expected_output_tokens

        for c in self.registry.all():
            if req.allowed_providers and c.provider not in req.allowed_providers:
                continue
            if req.denied_providers and c.provider in req.denied_providers:
                continue
            if req.required_tags and not set(req.required_tags).issubset(set(c.tags)):
                continue
            if req.require_streaming and not c.supports_streaming:
                continue
            if req.require_tools and not c.supports_tools:
                continue
            if req.require_vision and not c.supports_vision:
                continue
            if req.require_audio and not c.supports_audio:
                continue
            if c.context_window and needed_context > c.context_window:
                continue
            # Task compatibility: exact task, or GENERAL fallback.
            if req.task not in c.tasks and TaskType.GENERAL not in c.tasks:
                continue
            # Hard budget ceilings.
            if req.max_cost_usd is not None:
                if self._estimate_cost(c, req) > req.max_cost_usd:
                    continue
            if req.max_latency_ms is not None:
                if self._estimate_latency(c, req) > req.max_latency_ms:
                    continue
            out.append(c)
        return out

    # ----------------------------------------------------------------- scoring
    def _score(
        self,
        c: ModelCandidate,
        req: RoutingRequest,
        cost: float,
        latency: float,
    ) -> tuple[float, list[str]]:
        p = self.policy
        reasons: list[str] = []

        # Task match: exact task > general.
        if req.task in c.tasks and req.task is not TaskType.GENERAL:
            task_match = 1.0
            reasons.append(f"exact task match ({req.task.value})")
        elif TaskType.GENERAL in c.tasks:
            task_match = 0.6
        else:
            task_match = 0.0

        # Quality directly.
        quality = c.quality
        if c.quality >= 0.8:
            reasons.append("high-quality model")

        # Cost score: cheaper is better. Normalize against a soft $0.10/request.
        soft_cap = req.max_cost_usd or 0.10
        cost_score = max(0.0, 1.0 - (cost / soft_cap)) if soft_cap > 0 else 1.0

        # Latency score: faster is better. Normalize against soft 2s.
        soft_lat = req.max_latency_ms or 2_000.0
        latency_score = max(0.0, 1.0 - (latency / soft_lat)) if soft_lat > 0 else 1.0

        # Complexity fit: 1.0 inside band, decays outside.
        if c.min_complexity <= req.complexity <= c.max_complexity:
            complexity_fit = 1.0
        else:
            gap = min(
                abs(req.complexity - c.min_complexity),
                abs(req.complexity - c.max_complexity),
            )
            complexity_fit = max(0.0, 1.0 - gap * 2)

        # Kind preference.
        kind_pref = 0.5
        if req.prefer_kind is not None:
            kind_pref = 1.0 if c.kind == req.prefer_kind else 0.2
            if c.kind == req.prefer_kind:
                reasons.append(f"matches preferred kind ({c.kind.value})")
        elif req.prefer_local:
            kind_pref = 1.0 if c.kind == ModelKind.LOCAL else 0.3
            if c.kind == ModelKind.LOCAL:
                reasons.append("local model preferred (privacy/offline)")
        else:
            # Specialized models get a small boost when they exactly match the task.
            if c.kind == ModelKind.SPECIALIZED and req.task in c.tasks:
                kind_pref = 0.9
                reasons.append("specialized model for task")

        weights = [
            (p.task_match, task_match),
            (p.quality, quality),
            (p.cost, cost_score),
            (p.latency, latency_score),
            (p.complexity_fit, complexity_fit),
            (p.kind_preference, kind_pref),
        ]
        total_w = sum(w for w, _ in weights) or 1.0
        score = sum(w * s for w, s in weights) / total_w

        if cost == 0.0 and c.kind == ModelKind.LOCAL:
            reasons.append("zero marginal cost (local)")
        if latency <= 300:
            reasons.append(f"low latency (~{int(latency)}ms)")

        return score, reasons

    # ---------------------------------------------------------------- estimate
    @staticmethod
    def _estimate_cost(c: ModelCandidate, req: RoutingRequest) -> float:
        in_cost = (req.context_tokens / 1_000_000.0) * c.input_cost_per_mtok
        out_cost = (req.expected_output_tokens / 1_000_000.0) * c.output_cost_per_mtok
        return in_cost + out_cost

    @staticmethod
    def _estimate_latency(c: ModelCandidate, req: RoutingRequest) -> float:
        # Simple heuristic: base latency + per-output-token cost scaled by
        # quality (higher quality models tend to be slower per token).
        per_tok_ms = 8.0 + (c.quality * 12.0)
        return c.avg_latency_ms + (req.expected_output_tokens * per_tok_ms / 100.0)
