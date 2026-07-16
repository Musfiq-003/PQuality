"""Report Agent — renders the multi-agent run into a shareable report.

Delegates to :mod:`engines.report` when available; otherwise emits a
compact Markdown summary from the agent outputs.
"""
from __future__ import annotations

import json
from typing import Any

from agents.framework import (
    Agent,
    AgentConfig,
    AgentContext,
    Executor,
    HealthStatus,
    RetryPolicy,
)


def _render_markdown(payload: dict[str, Any]) -> str:
    lines = ["# Analysis Report", ""]
    review = payload.get("review") or {}
    if review:
        lines += [
            f"**Verdict:** `{review.get('verdict', 'n/a')}`  ",
            f"**Overall score:** {review.get('overall_score', 0):.2%}",
            "",
        ]
    outputs: dict[str, Any] = payload.get("agent_outputs") or {}
    for name, out in outputs.items():
        lines += [f"## {name}", "```json",
                  json.dumps(out, indent=2, default=str)[:2000], "```", ""]
    findings = review.get("findings") if isinstance(review, dict) else None
    if findings:
        lines += ["## Findings", *(f"- {f}" for f in findings), ""]
    return "\n".join(lines)


class _ReportExecutor(Executor):
    async def execute(self, ctx: AgentContext) -> Any:
        payload = ctx.task.input or {}
        fmt = str(payload.get("format", "markdown")).lower()
        try:
            from engines.report.engine import ReportEngine  # type: ignore
            engine = ReportEngine()
            content = await ctx.run_in_executor(
                None, lambda: engine.render(payload, format=fmt),
            ) if hasattr(ctx, "run_in_executor") else engine.render(payload, format=fmt)
            return {"format": fmt, "content": content}
        except Exception:
            if fmt == "json":
                content = json.dumps(payload, indent=2, default=str)
            else:
                content = _render_markdown(payload)
            return {"format": fmt if fmt in {"markdown", "json"} else "markdown",
                    "content": content}


class ReportAgent(Agent):
    def __init__(self, config: AgentConfig, **kwargs: Any) -> None:
        super().__init__(config, executor=_ReportExecutor(), **kwargs)

        async def _ok() -> tuple[HealthStatus, str]:
            return (HealthStatus.HEALTHY, "ready")

        self.health.register("report", _ok)


def build_report_agent(*, name: str = "report-agent",
                       timeout_s: float | None = 60.0) -> ReportAgent:
    return ReportAgent(AgentConfig(
        name=name,
        description="Renders a run's aggregated outputs as Markdown/JSON.",
        timeout_s=timeout_s,
        retry=RetryPolicy(max_attempts=1),
    ))


__all__ = ["ReportAgent", "build_report_agent"]
