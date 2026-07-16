"""Adapters that wrap each existing analysis engine as an async task fn.

Every adapter:

* accepts a ``TaskContext`` (from the orchestrator) and ``**kwargs``
* runs the underlying (often sync) engine in a thread executor
* returns a normalized dict:

    {
        "engine":          "<name>",
        "summary":         "<short human string>",
        "findings_count":  <int>,
        "severity_counts": {"critical": 0, ...},
        "data":            {<engine-specific payload>},
    }

Unavailable engines / import errors are surfaced as ``EngineUnavailable``
so the orchestrator marks the task FAILED (or SKIPPED if
``continue_on_error`` is set).
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Awaitable, Callable

from engines.orchestrator.workflow import TaskContext


class EngineUnavailable(RuntimeError):
    """Raised when an engine's dependencies are not installed."""


AdapterFn = Callable[..., Awaitable[dict[str, Any]]]


def _empty_severity() -> dict[str, int]:
    return {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}


async def _to_thread(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    return await asyncio.to_thread(fn, *args, **kwargs)


# --------------------------------------------------------------------- scanner
async def run_scanner(ctx: TaskContext, *, path: str, **_: Any) -> dict[str, Any]:
    from engines.scanner.scanner import ProjectScanner

    def _run() -> dict[str, Any]:
        scanner = ProjectScanner(load_entry_points=False)
        result = scanner.scan(path)
        return result.model_dump(mode="json")

    data = await _to_thread(_run)
    return {
        "engine": "scanner",
        "summary": f"{data.get('stats', {}).get('file_count', 0)} files scanned",
        "findings_count": 0,
        "severity_counts": _empty_severity(),
        "data": data,
    }


# ----------------------------------------------------------------- ast parser
async def run_ast_parser(ctx: TaskContext, *, path: str, **_: Any) -> dict[str, Any]:
    try:
        from engines.ast_parser.parser import ASTParser  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise EngineUnavailable(f"ast_parser: {exc}") from exc

    def _run() -> dict[str, Any]:
        parser = ASTParser()
        parsed = 0
        errors = 0
        for py in Path(path).rglob("*.py"):
            try:
                parser.parse_file(py)  # type: ignore[attr-defined]
                parsed += 1
            except Exception:  # noqa: BLE001
                errors += 1
        return {"parsed": parsed, "errors": errors}

    data = await _to_thread(_run)
    return {
        "engine": "ast_parser",
        "summary": f"{data['parsed']} files parsed ({data['errors']} errors)",
        "findings_count": data["errors"],
        "severity_counts": _empty_severity(),
        "data": data,
    }


# ----------------------------------------------------------- static analysis
async def run_static_analysis(
    ctx: TaskContext, *, path: str, **opts: Any
) -> dict[str, Any]:
    from engines.static_analysis.engine import StaticAnalysisEngine
    from engines.static_analysis.models import AnalysisRequest

    def _run() -> dict[str, Any]:
        engine = StaticAnalysisEngine()
        req = AnalysisRequest(paths=[path], **{k: v for k, v in opts.items() if k in {
            "exclude", "max_complexity", "max_function_length",
            "max_parameters", "max_nesting",
        }})
        report = engine.analyze(req, format="json")
        sev = _empty_severity()
        for f in report.findings:
            key = str(getattr(f.severity, "value", f.severity)).lower()
            if key in sev:
                sev[key] += 1
        return {
            "files_analyzed": report.files_analyzed,
            "findings_count": len(report.findings),
            "severity_counts": sev,
            "summary": report.summary,
            "run_id": report.run_id,
        }

    data = await _to_thread(_run)
    return {
        "engine": "static_analysis",
        "summary": f"{data['findings_count']} findings across {data['files_analyzed']} files",
        "findings_count": data["findings_count"],
        "severity_counts": data["severity_counts"],
        "data": data,
    }


# ------------------------------------------------------------------- security
async def run_security(ctx: TaskContext, *, path: str, **_: Any) -> dict[str, Any]:
    try:
        from agents.security.agent import SecurityAgent  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise EngineUnavailable(f"security: {exc}") from exc

    def _run() -> dict[str, Any]:
        agent = SecurityAgent()
        report = agent.scan(path) if hasattr(agent, "scan") else agent.run(path)  # type: ignore
        findings = getattr(report, "findings", []) or []
        sev = _empty_severity()
        for f in findings:
            key = str(getattr(f, "severity", "info")).lower()
            if key in sev:
                sev[key] += 1
        return {
            "findings_count": len(findings),
            "severity_counts": sev,
            "summary": getattr(report, "summary", ""),
        }

    data = await _to_thread(_run)
    return {
        "engine": "security",
        "summary": f"{data['findings_count']} security findings",
        "findings_count": data["findings_count"],
        "severity_counts": data["severity_counts"],
        "data": data,
    }


# -------------------------------------------------------------------- testing
async def run_testing(ctx: TaskContext, *, path: str, **_: Any) -> dict[str, Any]:
    try:
        from engines.testing.engine import TestingEngine  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise EngineUnavailable(f"testing: {exc}") from exc

    def _run() -> dict[str, Any]:
        engine = TestingEngine()
        report = engine.run(path) if hasattr(engine, "run") else engine.discover(path)  # type: ignore
        return {
            "passed": int(getattr(report, "passed", 0) or 0),
            "failed": int(getattr(report, "failed", 0) or 0),
            "skipped": int(getattr(report, "skipped", 0) or 0),
            "duration_ms": float(getattr(report, "duration_ms", 0.0) or 0.0),
        }

    data = await _to_thread(_run)
    findings = data["failed"]
    return {
        "engine": "testing",
        "summary": f"{data['passed']} passed / {data['failed']} failed / {data['skipped']} skipped",
        "findings_count": findings,
        "severity_counts": {**_empty_severity(), "high": findings},
        "data": data,
    }


# -------------------------------------------------------------- testing_agent
async def run_testing_agent(
    ctx: TaskContext,
    *,
    path: str,
    analyze_failures: bool = True,
    coverage: bool = False,
    parallel: int | None = None,
    keyword: str | None = None,
    markers: str | None = None,
    **_: Any,
) -> dict[str, Any]:
    """Runs the :class:`agents.testing.TestingAgent` end-to-end:

    pytest → coverage → LLM failure analysis (Ollama Qwen2.5-Coder first,
    OpenRouter fallback). Results are persisted to the agent's in-memory
    store and returned to the orchestrator in the standard envelope.
    """
    try:
        from agents.framework import Task
        from agents.testing import TestingTask, TestingTaskKind, build_testing_agent
    except Exception as exc:  # noqa: BLE001
        raise EngineUnavailable(f"testing_agent: {exc}") from exc

    agent = build_testing_agent()
    await agent.start()
    try:
        task = TestingTask(
            kind=TestingTaskKind.RUN,
            paths=[path],
            coverage=coverage,
            parallel=parallel,
            keyword=keyword,
            markers=markers,
        )
        run_res = await agent.run(Task(kind="run", input=task))
        run_out = run_res.output or {}
        run_result = run_out["run"]

        analyses: list[dict[str, Any]] = []
        if analyze_failures and run_result.failures:
            analyze_task = TestingTask(
                kind=TestingTaskKind.ANALYZE,
                failures=run_result.failures,
            )
            an_res = await agent.run(Task(kind="analyze", input=analyze_task))
            analyses = (an_res.output or {}).get("analyses", [])

    finally:
        await agent.stop()

    findings = run_result.failed + run_result.errors
    severity = _empty_severity()
    severity["high"] = findings
    return {
        "engine": "testing_agent",
        "summary": (
            f"{run_result.passed} passed / {run_result.failed} failed / "
            f"{run_result.skipped} skipped ({findings} findings)"
        ),
        "findings_count": findings,
        "severity_counts": severity,
        "data": {
            "run": run_result.model_dump(mode="json"),
            "analyses": analyses,
            "report": run_out["report"].model_dump(mode="json"),
        },
    }






# ------------------------------------------------------------------- coverage
async def run_coverage(ctx: TaskContext, *, path: str, **_: Any) -> dict[str, Any]:
    """Coverage adapter: prefers a pre-computed coverage.xml/coverage.json in
    the target path; otherwise returns a zeroed report so downstream reporting
    still works."""

    def _run() -> dict[str, Any]:
        root = Path(path)
        cov_json = root / "coverage.json"
        if cov_json.exists():
            import json

            payload = json.loads(cov_json.read_text())
            totals = payload.get("totals", {})
            return {
                "percent": float(totals.get("percent_covered", 0.0)),
                "lines_total": int(totals.get("num_statements", 0)),
                "lines_covered": int(totals.get("covered_lines", 0)),
                "source": "coverage.json",
            }
        return {"percent": 0.0, "lines_total": 0, "lines_covered": 0, "source": "none"}

    data = await _to_thread(_run)
    return {
        "engine": "coverage",
        "summary": f"{data['percent']:.1f}% line coverage",
        "findings_count": 0,
        "severity_counts": _empty_severity(),
        "data": data,
    }


# ------------------------------------------------------------------- mutation
async def run_mutation(ctx: TaskContext, *, path: str, **_: Any) -> dict[str, Any]:
    try:
        from engines.mutation.engine import MutationEngine  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise EngineUnavailable(f"mutation: {exc}") from exc

    def _run() -> dict[str, Any]:
        engine = MutationEngine()
        report = engine.run(path) if hasattr(engine, "run") else None  # type: ignore
        killed = int(getattr(report, "killed", 0) or 0) if report else 0
        survived = int(getattr(report, "survived", 0) or 0) if report else 0
        total = killed + survived
        score = 100.0 * killed / total if total else 0.0
        return {"killed": killed, "survived": survived, "score": score}

    data = await _to_thread(_run)
    return {
        "engine": "mutation",
        "summary": f"mutation score {data['score']:.1f}%",
        "findings_count": data["survived"],
        "severity_counts": {**_empty_severity(), "medium": data["survived"]},
        "data": data,
    }


# ---------------------------------------------------------------- performance
async def run_performance(ctx: TaskContext, *, path: str, **_: Any) -> dict[str, Any]:
    try:
        from agents.performance.agent import PerformanceAgent  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise EngineUnavailable(f"performance: {exc}") from exc

    def _run() -> dict[str, Any]:
        agent = PerformanceAgent()
        report = agent.profile(path) if hasattr(agent, "profile") else agent.run(path)  # type: ignore
        return {
            "samples": [
                s.model_dump() if hasattr(s, "model_dump") else dict(s)
                for s in getattr(report, "samples", []) or []
            ],
            "summary": getattr(report, "summary", ""),
        }

    data = await _to_thread(_run)
    return {
        "engine": "performance",
        "summary": data.get("summary") or f"{len(data['samples'])} performance samples",
        "findings_count": 0,
        "severity_counts": _empty_severity(),
        "data": data,
    }


# ------------------------------------------------------------- python_quality
async def run_python_quality(
    ctx: TaskContext, *, path: str, **opts: Any
) -> dict[str, Any]:
    """End-to-end Python analysis via the Python plugin.

    The adapter goes through the plugin registry so that lifecycle hooks
    (config, on_load / on_disable) own the analyzer instance. If the plugin
    manager isn't already initialised, we fall back to instantiating the
    analyzer directly — the plugin's ``on_load`` does exactly that.
    """

    def _resolve_analyzer():
        from plugins.python.analyzer import PythonQualityAnalyzer
        from plugins.python.registry import get_or_register_python_plugin

        try:
            record = get_or_register_python_plugin()
            svc = record.context.services.get("python.analyzer")
            if svc is not None:
                return svc
        except Exception:  # noqa: BLE001
            pass
        return PythonQualityAnalyzer(
            **{
                k: v for k, v in opts.items() if k in {
                    "max_complexity", "max_function_length",
                    "max_parameters", "max_nesting", "include_tests", "exclude",
                }
            }
        )

    def _run() -> dict[str, Any]:
        analyzer = _resolve_analyzer()
        return analyzer.analyze(path)

    data = await _to_thread(_run)
    stats = data.get("stats", {})
    issues = data.get("issues", [])
    severity = _empty_severity()
    for issue in issues:
        key = str(issue.get("severity", "info")).lower()
        if key in severity:
            severity[key] += 1
    return {
        "engine": "python_quality",
        "summary": (
            f"{stats.get('files', 0)} files, "
            f"{stats.get('functions', 0)} functions, "
            f"{stats.get('classes', 0)} classes, "
            f"{len(issues)} issues"
        ),
        "findings_count": len(issues),
        "severity_counts": severity,
        "data": data,
    }


ADAPTERS: dict[str, AdapterFn] = {
    "scanner": run_scanner,
    "ast_parser": run_ast_parser,
    "static_analysis": run_static_analysis,
    "security": run_security,
    "testing": run_testing,
    "testing_agent": run_testing_agent,

    "coverage": run_coverage,
    "mutation": run_mutation,
    "performance": run_performance,
    "python_quality": run_python_quality,
}


def build_workflow_dag(engines: list[str]) -> list[tuple[str, list[str]]]:
    """Return ``[(engine, depends_on), ...]`` honoring inter-engine deps.

    * ``ast_parser`` waits on ``scanner``
    * ``static_analysis``, ``security`` depend on ``ast_parser`` when both requested
    * ``coverage`` depends on ``testing`` when both requested
    * ``mutation`` depends on ``testing`` when both requested
    """
    present = {e for e in engines if e in ADAPTERS}
    edges: dict[str, list[str]] = {e: [] for e in engines if e in present}
    deps = {
        "ast_parser": ["scanner"],
        "static_analysis": ["ast_parser"],
        "security": ["scanner"],
        "coverage": ["testing"],
        "mutation": ["testing"],
    }
    for eng, ds in deps.items():
        if eng in present:
            edges[eng] = [d for d in ds if d in present]
    return [(e, edges[e]) for e in engines if e in present]
