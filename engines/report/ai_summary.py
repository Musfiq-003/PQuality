"""AI-powered executive summary via the Lovable AI Gateway.

Falls back to a deterministic heuristic summary if the gateway is
unavailable or fails, so report generation never crashes on network issues.
"""
from __future__ import annotations

import json
import os
from typing import Any

from engines.report.models import (
    CoverageData,
    PerformanceData,
    ReportRequest,
    SecurityData,
    Severity,
)

_ENDPOINT = "https://ai.gateway.lovable.dev/v1/chat/completions"
_MODEL = "google/gemini-3-flash-preview"


async def generate_summary(request: ReportRequest) -> str:
    """Return a short Markdown summary of the report."""
    facts = _collect_facts(request)
    api_key = os.environ.get("LOVABLE_API_KEY")
    if not api_key or not request.ai_summary:
        return _heuristic_summary(facts, request)

    try:
        return await _gateway_summary(api_key, request, facts)
    except Exception as exc:  # pragma: no cover - network dependent
        return (
            _heuristic_summary(facts, request)
            + f"\n\n> _AI summary unavailable ({type(exc).__name__}); showing heuristic summary._"
        )


# ---------- Fact extraction ----------

def _collect_facts(req: ReportRequest) -> dict[str, Any]:
    facts: dict[str, Any] = {"project": req.project}
    if req.coverage:
        facts["coverage"] = {
            "percent": round(req.coverage.percent, 2),
            "lines_covered": req.coverage.lines_covered,
            "lines_total": req.coverage.lines_total,
            "worst_files": sorted(
                ({"path": f.path, "percent": round(f.percent, 1)} for f in req.coverage.files),
                key=lambda f: f["percent"],
            )[:5],
        }
    if req.security:
        counts = req.security.counts()
        facts["security"] = {
            "total": sum(counts.values()),
            "by_severity": counts,
            "top": [
                {"id": f.id, "title": f.title, "severity": f.severity.value}
                for f in sorted(
                    req.security.findings,
                    key=lambda f: _SEVERITY_ORDER[f.severity],
                )[:5]
            ],
        }
    if req.performance:
        worst = req.performance.worst_p95()
        facts["performance"] = {
            "slo_p95_ms": req.performance.slo_p95_ms,
            "worst": None
            if not worst
            else {"label": worst.label, "p95_ms": worst.p95_ms, "p99_ms": worst.p99_ms},
        }
    return facts


_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.INFO: 4,
}


# ---------- Gateway call ----------

async def _gateway_summary(api_key: str, req: ReportRequest, facts: dict[str, Any]) -> str:
    import httpx  # local import so the engine works without httpx installed

    system = (
        "You are a senior engineering lead writing the executive summary of a "
        "software quality report. Respond in concise GitHub-flavored Markdown "
        "with: (1) a one-paragraph overall status, (2) a bulleted list of the "
        "top risks, (3) a bulleted list of recommended next actions. No preamble."
    )
    user = f"Project: {req.project}\n\nFacts (JSON):\n```json\n{json.dumps(facts, indent=2)}\n```"
    payload = {
        "model": _MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    headers = {
        "Lovable-API-Key": api_key,
        "X-Lovable-AIG-SDK": "engines-report",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(_ENDPOINT, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return (data.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()


# ---------- Heuristic fallback ----------

def _heuristic_summary(facts: dict[str, Any], req: ReportRequest) -> str:
    lines = [f"### Executive summary — {req.project}", ""]
    status_parts: list[str] = []

    cov = facts.get("coverage")
    if cov:
        pct = cov["percent"]
        badge = "healthy" if pct >= 80 else "at risk" if pct >= 60 else "critical"
        status_parts.append(f"coverage **{pct}%** ({badge})")

    sec = facts.get("security")
    if sec:
        by = sec["by_severity"]
        crit_high = by.get("critical", 0) + by.get("high", 0)
        badge = "clean" if crit_high == 0 else f"{crit_high} high/critical"
        status_parts.append(f"security: {badge}")

    perf = facts.get("performance")
    if perf and perf.get("worst"):
        w = perf["worst"]
        status_parts.append(f"slowest endpoint **{w['label']}** at p95 {w['p95_ms']} ms")

    lines.append(
        "Overall status: " + (", ".join(status_parts) if status_parts else "no data supplied")
        + "."
    )

    risks: list[str] = []
    if cov and cov["percent"] < 80:
        risks.append(f"Coverage is {cov['percent']}%, below the 80% target.")
    if sec:
        for f in sec.get("top", [])[:3]:
            risks.append(f"{f['severity'].upper()} — {f['title']} (`{f['id']}`)")
    if perf and perf.get("slo_p95_ms") and perf.get("worst"):
        if perf["worst"]["p95_ms"] > perf["slo_p95_ms"]:
            risks.append(
                f"`{perf['worst']['label']}` p95 {perf['worst']['p95_ms']} ms exceeds "
                f"SLO {perf['slo_p95_ms']} ms."
            )
    if risks:
        lines.extend(["", "**Top risks**"] + [f"- {r}" for r in risks])

    actions: list[str] = []
    if cov and cov.get("worst_files"):
        worst = cov["worst_files"][0]
        actions.append(f"Add tests for `{worst['path']}` (currently {worst['percent']}%).")
    if sec and sec["by_severity"].get("critical", 0):
        actions.append("Triage and remediate all CRITICAL findings before next release.")
    if perf and perf.get("worst"):
        actions.append(f"Profile `{perf['worst']['label']}` and cut p95 latency.")
    if actions:
        lines.extend(["", "**Recommended actions**"] + [f"- {a}" for a in actions])

    return "\n".join(lines)
