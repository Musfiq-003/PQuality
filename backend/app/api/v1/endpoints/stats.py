"""Aggregated dashboard endpoints derived from analysis jobs / results."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.dependencies.db import get_db_session
from app.models.workflow import AnalysisJob, AnalysisResult

router = APIRouter(tags=["stats"])


# ---------- helpers ------------------------------------------------------

async def _recent_jobs_with_results(
    session: AsyncSession, *, limit: int = 100
) -> list[AnalysisJob]:
    stmt = (
        select(AnalysisJob)
        .order_by(AnalysisJob.created_at.desc())
        .limit(limit)
        .options(selectinload(AnalysisJob.results), selectinload(AnalysisJob.executions))
    )
    return list((await session.execute(stmt)).scalars().all())


def _first_result(job: AnalysisJob, engine: str) -> AnalysisResult | None:
    return next((r for r in job.results if r.engine == engine), None)


# ---------- projects -----------------------------------------------------

@router.get("/projects")
async def list_projects(session: AsyncSession = Depends(get_db_session)) -> list[dict]:
    """Distinct project list with aggregated latest metrics."""
    stmt = (
        select(
            AnalysisJob.project,
            func.count(AnalysisJob.id),
            func.max(AnalysisJob.updated_at),
        )
        .group_by(AnalysisJob.project)
        .order_by(func.max(AnalysisJob.updated_at).desc())
    )
    rows = (await session.execute(stmt)).all()
    out: list[dict] = []
    for project, job_count, updated in rows:
        latest = (
            await session.execute(
                select(AnalysisJob)
                .where(AnalysisJob.project == project)
                .order_by(AnalysisJob.created_at.desc())
                .limit(1)
                .options(selectinload(AnalysisJob.results))
            )
        ).scalar_one_or_none()
        coverage = tests = findings = None
        lang = "unknown"
        if latest is not None:
            cov = _first_result(latest, "coverage")
            if cov and isinstance(cov.data, dict):
                coverage = cov.data.get("line_coverage") or cov.data.get("coverage")
            testing = _first_result(latest, "testing") or _first_result(latest, "testing_agent")
            if testing and isinstance(testing.data, dict):
                tests = testing.data.get("total") or testing.findings_count
            sec = _first_result(latest, "security")
            if sec:
                findings = sec.findings_count
            scanner = _first_result(latest, "scanner")
            if scanner and isinstance(scanner.data, dict):
                langs = scanner.data.get("languages") or {}
                if langs:
                    lang = max(langs, key=lambda k: langs[k])
        out.append({
            "name": project,
            "job_count": job_count,
            "updated_at": updated.isoformat() if updated else None,
            "coverage": coverage,
            "tests": tests,
            "findings": findings,
            "language": lang,
            "latest_job_id": str(latest.id) if latest else None,
            "latest_status": latest.status if latest else None,
        })
    return out


# ---------- overview -----------------------------------------------------

@router.get("/stats/overview")
async def stats_overview(session: AsyncSession = Depends(get_db_session)) -> dict[str, Any]:
    jobs = await _recent_jobs_with_results(session, limit=50)
    total_tests = passing = failing = 0
    coverage_values: list[float] = []
    findings_total = 0
    severity: Counter[str] = Counter()
    p95_values: list[float] = []

    for job in jobs:
        for r in job.results:
            d = r.data if isinstance(r.data, dict) else {}
            if r.engine in ("testing", "testing_agent"):
                total_tests += int(d.get("total") or 0)
                passing += int(d.get("passed") or 0)
                failing += int(d.get("failed") or 0)
            elif r.engine == "coverage":
                v = d.get("line_coverage") or d.get("coverage")
                if isinstance(v, (int, float)):
                    coverage_values.append(float(v))
            elif r.engine == "security":
                findings_total += r.findings_count
                for k, v in (r.severity_counts or {}).items():
                    severity[k] += int(v)
            elif r.engine == "performance":
                p95 = d.get("p95_ms") or d.get("p95")
                if isinstance(p95, (int, float)):
                    p95_values.append(float(p95))

    return {
        "total_tests": total_tests,
        "passing": passing,
        "failing": failing,
        "coverage": round(sum(coverage_values) / len(coverage_values), 2) if coverage_values else None,
        "open_findings": findings_total,
        "severity": dict(severity),
        "p95_ms": round(sum(p95_values) / len(p95_values), 2) if p95_values else None,
        "jobs_analyzed": len(jobs),
    }


# ---------- tests --------------------------------------------------------

@router.get("/stats/tests")
async def stats_tests(session: AsyncSession = Depends(get_db_session)) -> dict[str, Any]:
    jobs = await _recent_jobs_with_results(session, limit=50)
    runs: list[dict] = []
    total = passing = failing = 0
    for job in jobs:
        r = _first_result(job, "testing") or _first_result(job, "testing_agent")
        if r is None:
            continue
        d = r.data if isinstance(r.data, dict) else {}
        passed = int(d.get("passed") or 0)
        failed = int(d.get("failed") or 0)
        total += int(d.get("total") or (passed + failed))
        passing += passed
        failing += failed
        runs.append({
            "job_id": str(job.id),
            "project": job.project,
            "status": "failed" if failed > 0 else "passed",
            "passed": passed,
            "failed": failed,
            "duration_ms": d.get("duration_ms"),
            "created_at": job.created_at.isoformat(),
        })
    return {"total": total, "passing": passing, "failing": failing, "runs": runs}


# ---------- coverage -----------------------------------------------------

@router.get("/stats/coverage")
async def stats_coverage(session: AsyncSession = Depends(get_db_session)) -> dict[str, Any]:
    jobs = await _recent_jobs_with_results(session, limit=50)
    packages: dict[str, dict[str, float]] = defaultdict(lambda: {"lines": 0.0, "branches": 0.0, "n": 0})
    line_values: list[float] = []
    branch_values: list[float] = []
    files: list[dict] = []
    uncovered = 0
    for job in jobs:
        r = _first_result(job, "coverage")
        if r is None:
            continue
        d = r.data if isinstance(r.data, dict) else {}
        lc = d.get("line_coverage") or d.get("coverage")
        bc = d.get("branch_coverage")
        if isinstance(lc, (int, float)):
            line_values.append(float(lc))
        if isinstance(bc, (int, float)):
            branch_values.append(float(bc))
        uncovered += int(d.get("uncovered_lines") or 0)
        for pkg, pcov in (d.get("packages") or {}).items():
            pl = float(pcov.get("lines") or pcov.get("line") or 0)
            pb = float(pcov.get("branches") or pcov.get("branch") or 0)
            packages[pkg]["lines"] += pl
            packages[pkg]["branches"] += pb
            packages[pkg]["n"] += 1
        for f in (d.get("files") or [])[:20]:
            files.append({
                "file": f.get("file") or f.get("path"),
                "coverage": f.get("coverage") or f.get("line_coverage") or 0,
            })
    pkg_out = [
        {"name": k, "lines": round(v["lines"] / v["n"], 1), "branches": round(v["branches"] / v["n"], 1)}
        for k, v in packages.items() if v["n"]
    ]
    files.sort(key=lambda x: x["coverage"])
    return {
        "line_coverage": round(sum(line_values) / len(line_values), 2) if line_values else None,
        "branch_coverage": round(sum(branch_values) / len(branch_values), 2) if branch_values else None,
        "uncovered_lines": uncovered,
        "packages": pkg_out,
        "files": files[:10],
    }


# ---------- security -----------------------------------------------------

@router.get("/stats/security")
async def stats_security(session: AsyncSession = Depends(get_db_session)) -> dict[str, Any]:
    jobs = await _recent_jobs_with_results(session, limit=50)
    findings: list[dict] = []
    severity: Counter[str] = Counter()
    for job in jobs:
        r = _first_result(job, "security")
        if r is None:
            continue
        d = r.data if isinstance(r.data, dict) else {}
        for k, v in (r.severity_counts or {}).items():
            severity[k] += int(v)
        for f in (d.get("findings") or [])[:50]:
            findings.append({
                "project": job.project,
                "rule": f.get("rule") or f.get("id"),
                "scanner": f.get("scanner") or f.get("tool"),
                "file": f.get("file") or f.get("path"),
                "line": f.get("line"),
                "severity": (f.get("severity") or "low").lower(),
                "title": f.get("title") or f.get("message"),
            })
    return {"severity": dict(severity), "total": sum(severity.values()), "findings": findings[:100]}


# ---------- performance --------------------------------------------------

@router.get("/stats/performance")
async def stats_performance(session: AsyncSession = Depends(get_db_session)) -> dict[str, Any]:
    jobs = await _recent_jobs_with_results(session, limit=50)
    metrics: list[dict] = []
    p50s: list[float] = []
    p95s: list[float] = []
    p99s: list[float] = []
    for job in jobs:
        r = _first_result(job, "performance")
        if r is None:
            continue
        d = r.data if isinstance(r.data, dict) else {}
        p50 = d.get("p50_ms") or d.get("p50")
        p95 = d.get("p95_ms") or d.get("p95")
        p99 = d.get("p99_ms") or d.get("p99")
        if isinstance(p50, (int, float)): p50s.append(float(p50))
        if isinstance(p95, (int, float)): p95s.append(float(p95))
        if isinstance(p99, (int, float)): p99s.append(float(p99))
        for m in (d.get("benchmarks") or d.get("metrics") or []):
            metrics.append({
                "project": job.project,
                "name": m.get("name"),
                "p50_ms": m.get("p50_ms") or m.get("p50"),
                "p95_ms": m.get("p95_ms") or m.get("p95"),
                "created_at": job.created_at.isoformat(),
            })

    def avg(xs: list[float]) -> float | None:
        return round(sum(xs) / len(xs), 2) if xs else None

    return {"p50_ms": avg(p50s), "p95_ms": avg(p95s), "p99_ms": avg(p99s), "benchmarks": metrics[:50]}


# ---------- reports ------------------------------------------------------

@router.get("/reports")
async def list_reports(session: AsyncSession = Depends(get_db_session)) -> list[dict]:
    jobs = await _recent_jobs_with_results(session, limit=50)
    out: list[dict] = []
    for job in jobs:
        pointer = _first_result(job, "__report__")
        if pointer is None:
            continue
        out.append({
            "job_id": str(job.id),
            "project": job.project,
            "report_id": pointer.report_id,
            "created_at": job.created_at.isoformat(),
            "status": job.status,
            "artifacts": (pointer.data or {}).get("artifacts", []),
        })
    return out
