"""Review Agent — synthesizes a code-review verdict from upstream agent results.

Consumes the ``AggregatedRun.results`` (or a plain dict) and produces a
scored review with per-domain findings and recommended actions. Uses
deterministic rules by default; when an LLM client is provided it enriches
the summary via the Ollama-first Qwen client used by the Testing Agent.
"""
from __future__ import annotations

from typing import Any

from agents.framework import (
    Agent,
    AgentConfig,
    AgentContext,
    Executor,
    HealthStatus,
    RetryPolicy,
)

_DOMAIN_WEIGHTS = {
    "testing": 0.30,
    "coverage": 0.15,
    "security": 0.25,
    "performance": 0.15,
    "documentation": 0.10,
    "project": 0.05,
}


def _score_domain(name: str, output: Any) -> tuple[float, list[str]]:
    findings: list[str] = []
    score = 1.0
    if not isinstance(output, dict):
        return 0.5, ["no structured output"]
    if name == "testing":
        failed = int(output.get("failed", 0) or 0)
        total = int(output.get("total", 0) or 0)
        if total:
            score = max(0.0, 1.0 - (failed / total))
        if failed:
            findings.append(f"{failed} failing tests")
    elif name == "coverage":
        pct = float(output.get("coverage", output.get("percent", 0.0)) or 0.0)
        pct = pct / 100.0 if pct > 1.0 else pct
        score = pct
        if pct < 0.7:
            findings.append(f"low coverage: {pct:.0%}")
    elif name == "security":
        n = int(output.get("findings_count", len(output.get("findings", []))) or 0)
        score = max(0.0, 1.0 - min(1.0, n / 10.0))
        if n:
            findings.append(f"{n} security findings")
    elif name == "performance":
        regressions = int(output.get("regressions", 0) or 0)
        score = max(0.0, 1.0 - min(1.0, regressions / 5.0))
        if regressions:
            findings.append(f"{regressions} perf regressions")
    elif name == "documentation":
        score = float(output.get("coverage", 1.0) or 1.0)
        if score < 0.6:
            findings.append(f"docstring coverage {score:.0%}")
    return score, findings


class _ReviewExecutor(Executor):
    async def execute(self, ctx: AgentContext) -> Any:
        payload = ctx.task.input or {}
        agent_outputs: dict[str, Any] = (
            payload.get("agent_outputs")
            if isinstance(payload, dict) else {}
        ) or {}

        per_domain: dict[str, dict[str, Any]] = {}
        total_score = 0.0
        total_weight = 0.0
        all_findings: list[str] = []
        for name, out in agent_outputs.items():
            weight = _DOMAIN_WEIGHTS.get(name, 0.05)
            score, findings = _score_domain(name, out)
            per_domain[name] = {"score": round(score, 4),
                                "weight": weight, "findings": findings}
            total_score += score * weight
            total_weight += weight
            all_findings.extend(f"[{name}] {f}" for f in findings)

        overall = total_score / total_weight if total_weight else 1.0
        verdict = (
            "approve" if overall >= 0.85
            else "approve_with_changes" if overall >= 0.65
            else "request_changes"
        )
        return {
            "overall_score": round(overall, 4),
            "verdict": verdict,
            "domains": per_domain,
            "findings": all_findings,
        }


class ReviewAgent(Agent):
    def __init__(self, config: AgentConfig, **kwargs: Any) -> None:
        super().__init__(config, executor=_ReviewExecutor(), **kwargs)

        async def _ok() -> tuple[HealthStatus, str]:
            return (HealthStatus.HEALTHY, "ready")

        self.health.register("review", _ok)


def build_review_agent(*, name: str = "review-agent",
                       timeout_s: float | None = 60.0) -> ReviewAgent:
    return ReviewAgent(AgentConfig(
        name=name,
        description="Aggregates upstream agent findings into a review verdict.",
        timeout_s=timeout_s,
        retry=RetryPolicy(max_attempts=1),
    ))


__all__ = ["ReviewAgent", "build_review_agent"]
