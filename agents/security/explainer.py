"""LLM-powered explanations for security findings."""
from __future__ import annotations

from agents.security.models import Finding

try:  # pragma: no cover - optional dependency
    from llm.gateway import LLMGateway
except Exception:  # pragma: no cover
    LLMGateway = None  # type: ignore[assignment]


_PROMPT = """You are a senior application-security engineer. Explain the
following finding in plain language for a developer who must fix it.

Return a short response (max ~180 words) with three sections:
1. **What it means** — the vulnerability class and concrete risk.
2. **Why it matters** — realistic exploit / business impact.
3. **How to fix it** — concrete, code-level remediation steps.

Finding:
- Scanner: {scanner}
- Rule: {rule}
- Severity: {severity}
- Title: {title}
- Location: {location}
- Message: {message}
- Snippet:
{snippet}
"""


class AIExplainer:
    """Wraps an :class:`LLMGateway` (or any compatible object) to enrich findings."""

    def __init__(self, gateway: "LLMGateway | None" = None,
                 model: str | None = None) -> None:
        self.gateway = gateway
        self.model = model

    async def explain(self, finding: Finding) -> str:
        if self.gateway is None:
            return self._fallback(finding)
        prompt = _PROMPT.format(
            scanner=finding.scanner.value,
            rule=finding.rule_id or "-",
            severity=finding.severity.value,
            title=finding.title,
            location=f"{finding.path or '-'}:{finding.line or '-'}",
            message=finding.message or "-",
            snippet=(finding.snippet or "-")[:1200],
        )
        try:
            return await _call_gateway(self.gateway, prompt, self.model)
        except Exception as exc:  # pragma: no cover - runtime resilience
            return f"{self._fallback(finding)}\n\n_LLM unavailable: {exc}_"

    async def explain_many(self, findings: list[Finding]) -> list[Finding]:
        for f in findings:
            f.explanation = await self.explain(f)
        return findings

    def _fallback(self, finding: Finding) -> str:
        lines = [
            f"**{finding.title}** ({finding.severity.value.upper()}) from "
            f"`{finding.scanner.value}`.",
            "",
            finding.message or "No description provided by the scanner.",
        ]
        if finding.fixed_versions:
            lines.append(
                f"Upgrade `{finding.package}` to one of: "
                f"{', '.join(finding.fixed_versions)}."
            )
        if finding.references:
            lines.append("References: " + ", ".join(finding.references[:3]))
        return "\n".join(lines)


async def _call_gateway(gateway: object, prompt: str, model: str | None) -> str:
    """Best-effort adapter around a variety of gateway signatures."""
    for method in ("complete", "chat", "generate", "acomplete"):
        fn = getattr(gateway, method, None)
        if fn is None:
            continue
        kwargs = {"model": model} if model else {}
        result = fn(prompt, **kwargs)
        if hasattr(result, "__await__"):
            result = await result
        if isinstance(result, str):
            return result.strip()
        for attr in ("text", "content", "output"):
            v = getattr(result, attr, None)
            if isinstance(v, str):
                return v.strip()
        if isinstance(result, dict):
            for k in ("text", "content", "output"):
                if isinstance(result.get(k), str):
                    return result[k].strip()
    raise RuntimeError("No compatible completion method on LLM gateway")
