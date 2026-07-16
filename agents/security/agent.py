"""`SecurityAgent` — runs Bandit, Semgrep, pip-audit, and a secret scanner."""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from agents.framework import (
    Agent,
    AgentConfig,
    AgentContext,
    Executor,
    HealthStatus,
    RetryPolicy,
)
from agents.security.explainer import AIExplainer
from agents.security.models import (
    ScannerName,
    ScannerRun,
    ScanResult,
    ScanSummary,
    SecurityTask,
    SecurityTaskKind,
    SEVERITY_ORDER,
    Severity,
)
from agents.security.reporter import SecurityReporter
from agents.security.scanners import (
    BanditScanner,
    PipAuditScanner,
    Scanner,
    SecretScanner,
    SemgrepScanner,
)
from agents.security.store import InMemorySecurityStore, SecurityStore

try:  # pragma: no cover - optional dependency
    from llm.gateway import LLMGateway
except Exception:  # pragma: no cover
    LLMGateway = None  # type: ignore[assignment]


class _SecurityExecutor(Executor):
    def __init__(self, agent_ref: "SecurityAgent") -> None:
        self._agent = agent_ref

    async def execute(self, ctx: AgentContext) -> Any:
        payload = ctx.task.input
        task = payload if isinstance(payload, SecurityTask) \
            else SecurityTask.model_validate(payload or {})

        ctx.logger.info("security.task", kind=task.kind.value)
        agent = self._agent
        run_id = ctx.task.id

        if task.kind is SecurityTaskKind.SCAN:
            result = await agent._run_scan(task)
            await agent.store.save_result(run_id, result)
            report = agent.reporter.render(
                result, format=task.report_format, run_id=run_id,
            )
            await agent.store.save_report(run_id, report)
            await ctx.remember(f"sec:{run_id}", result.model_dump(mode="json"),
                               "security_scan")
            return {"result": result, "report": report}

        if task.kind is SecurityTaskKind.EXPLAIN:
            result = await _resolve_result(task, ctx)
            top = _top_findings(result, task.explain_top_n)
            await agent.explainer.explain_many(top)
            # Merge back into result findings by id
            explained = {f.id: f for f in top}
            for f in result.findings:
                if f.id in explained:
                    f.explanation = explained[f.id].explanation
            await agent.store.save_result(run_id, result)
            return {"result": result, "explained": top}

        if task.kind is SecurityTaskKind.REPORT:
            result = await _resolve_result(task, ctx)
            report = agent.reporter.render(
                result, format=task.report_format, run_id=run_id,
            )
            await agent.store.save_report(run_id, report)
            return {"report": report}

        raise ValueError(f"Unknown security task kind: {task.kind}")


async def _resolve_result(task: SecurityTask, ctx: AgentContext) -> ScanResult:
    if task.scan_result is not None:
        return task.scan_result
    memo = await ctx.recall(f"sec:{ctx.task.id}")
    if memo:
        return ScanResult.model_validate(memo)
    raise ValueError(
        "scan_result is required (or run a SCAN task first in the same context)"
    )


def _top_findings(result: ScanResult, n: int):
    ranked = sorted(
        result.findings,
        key=lambda f: (-SEVERITY_ORDER[f.severity], f.scanner.value),
    )
    return ranked[:n]


class SecurityAgent(Agent):
    """Agent that runs Bandit + Semgrep + pip-audit + secret scanner."""

    def __init__(
        self,
        config: AgentConfig,
        *,
        scanners: dict[ScannerName, Scanner] | None = None,
        explainer: AIExplainer | None = None,
        reporter: SecurityReporter | None = None,
        store: SecurityStore | None = None,
        **agent_kwargs: Any,
    ) -> None:
        self.scanners: dict[ScannerName, Scanner] = scanners or {
            ScannerName.BANDIT: BanditScanner(),
            ScannerName.SEMGREP: SemgrepScanner(),
            ScannerName.PIP_AUDIT: PipAuditScanner(),
            ScannerName.SECRETS: SecretScanner(),
        }
        self.explainer = explainer or AIExplainer()
        self.reporter = reporter or SecurityReporter()
        self.store = store or InMemorySecurityStore()
        super().__init__(config, executor=_SecurityExecutor(self), **agent_kwargs)
        self._register_health_checks()

    async def _run_scan(self, task: SecurityTask) -> ScanResult:
        started = datetime.utcnow()
        selected = [self.scanners[n] for n in task.scanners if n in self.scanners]
        outputs = await asyncio.gather(
            *(s.scan(task) for s in selected), return_exceptions=True,
        )

        findings = []
        runs: list[ScannerRun] = []
        for scanner, out in zip(selected, outputs):
            if isinstance(out, BaseException):
                runs.append(ScannerRun(
                    scanner=scanner.name, executed=True, ok=False,
                    error=f"{type(out).__name__}: {out}",
                ))
                continue
            fs, run = out
            findings.extend(fs)
            runs.append(run)

        # Filter by severity + cap
        min_rank = SEVERITY_ORDER[task.min_severity]
        findings = [f for f in findings if SEVERITY_ORDER[f.severity] >= min_rank]
        findings.sort(key=lambda f: (-SEVERITY_ORDER[f.severity], f.scanner.value,
                                     f.path or "", f.line or 0))
        if task.max_findings:
            findings = findings[: task.max_findings]

        summary = _build_summary(findings, task)
        finished = datetime.utcnow()
        return ScanResult(
            started_at=started, finished_at=finished,
            duration_s=(finished - started).total_seconds(),
            findings=findings, runs=runs, summary=summary,
        )

    def _register_health_checks(self) -> None:
        import importlib.util

        def make_check(module: str, label: str):
            async def check() -> tuple[HealthStatus, str]:
                found = importlib.util.find_spec(module) is not None
                return (
                    (HealthStatus.HEALTHY, f"{label} available") if found
                    else (HealthStatus.DEGRADED, f"{label} not installed")
                )
            return check

        self.health.register("bandit", make_check("bandit", "bandit"))
        self.health.register("semgrep", make_check("semgrep", "semgrep"))
        self.health.register("pip_audit", make_check("pip_audit", "pip-audit"))

        async def secrets_ok() -> tuple[HealthStatus, str]:
            return HealthStatus.HEALTHY, "secret scanner ready"

        self.health.register("secrets", secrets_ok)


def _build_summary(findings, task: SecurityTask) -> ScanSummary:
    by_sev: dict[Severity, int] = {}
    by_scan: dict[ScannerName, int] = {}
    highest = None
    highest_rank = -1
    for f in findings:
        by_sev[f.severity] = by_sev.get(f.severity, 0) + 1
        by_scan[f.scanner] = by_scan.get(f.scanner, 0) + 1
        rank = SEVERITY_ORDER[f.severity]
        if rank > highest_rank:
            highest_rank = rank
            highest = f.severity
    failed = False
    if task.fail_on is not None and highest is not None:
        failed = SEVERITY_ORDER[highest] >= SEVERITY_ORDER[task.fail_on]
    return ScanSummary(
        total=len(findings), by_severity=by_sev, by_scanner=by_scan,
        highest_severity=highest, failed=failed,
    )


def build_security_agent(
    *,
    gateway: "LLMGateway | None" = None,
    store: SecurityStore | None = None,
    name: str = "security-agent",
    timeout_s: float | None = 1800.0,
    retry: RetryPolicy | None = None,
) -> SecurityAgent:
    """Convenience factory wiring scanners + explainer + reporter + store."""
    return SecurityAgent(
        AgentConfig(
            name=name,
            description="Runs Bandit, Semgrep, pip-audit, and a secret scanner; "
                        "generates reports and AI explanations.",
            timeout_s=timeout_s,
            retry=retry or RetryPolicy(max_attempts=1),
        ),
        explainer=AIExplainer(gateway=gateway),
        store=store or InMemorySecurityStore(),
    )
