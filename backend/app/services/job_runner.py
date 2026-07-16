"""Job runner: assembles a workflow, executes it via the orchestrator,
aggregates per-engine results, persists them, and generates a report.

This is the glue between:

    engines.orchestrator  (task DAG)
    engine adapters       (each analysis engine)
    engines.report        (report generation)
    ORM models            (persistence)
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.database import Database
from app.models.workflow import (
    AnalysisJob,
    AnalysisResult,
    EngineExecution,
    EngineStatus,
    JobStatus,
)
from app.services.engine_adapters import ADAPTERS, EngineUnavailable, build_workflow_dag
from engines.orchestrator.models import RetryPolicy, TaskStatus, WorkflowRun
from engines.orchestrator.orchestrator import WorkflowOrchestrator
from engines.orchestrator.workflow import TaskContext, WorkflowBuilder
from engines.report.engine import ReportEngine
from engines.report.models import (
    CoverageData,
    PerformanceData,
    PerformanceSample,
    ReportFormat,
    ReportRequest,
    SecurityData,
    SecurityFinding,
    Severity,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class JobRunner:
    """Executes an ``AnalysisJob`` end to end."""

    def __init__(self, database: Database) -> None:
        self._db = database
        self._orchestrator = WorkflowOrchestrator()
        self._report_engine = ReportEngine()

    async def run(self, job_id: UUID) -> None:
        # 1. Load the job in its own transaction, flip to RUNNING.
        async with self._db.session() as session:
            job = await session.get(AnalysisJob, job_id)
            if job is None:
                return
            job.status = JobStatus.RUNNING.value
            job.started_at = _now()
            job.progress = 0.0
            job.error = None
            # Pre-create EngineExecution rows so the API can show progress.
            existing = {ee.engine for ee in job.executions}
            for engine in job.engines:
                if engine not in existing and engine in ADAPTERS:
                    session.add(
                        EngineExecution(
                            job_id=job.id,
                            engine=engine,
                            status=EngineStatus.PENDING.value,
                        )
                    )
            target_path = job.target_path
            engines = list(job.engines)
            options = dict(job.options)
            project = job.project

        # 2. Build the DAG and execute it.
        collected: dict[str, dict[str, Any]] = {}
        completed = 0
        total = sum(1 for e in engines if e in ADAPTERS)
        total = max(total, 1)

        async def _make_task(engine_name: str):
            adapter = ADAPTERS[engine_name]

            async def _fn(ctx: TaskContext, **kwargs: Any) -> dict[str, Any]:
                nonlocal completed
                await self._mark_execution(
                    job_id, engine_name, EngineStatus.RUNNING, started_at=_now()
                )
                started = _now()
                try:
                    payload = await adapter(ctx, path=target_path, **options, **kwargs)
                except EngineUnavailable as exc:
                    await self._mark_execution(
                        job_id, engine_name, EngineStatus.SKIPPED,
                        finished_at=_now(), error=str(exc),
                    )
                    raise
                dur_ms = (_now() - started).total_seconds() * 1000.0
                collected[engine_name] = payload
                await self._persist_result(job_id, engine_name, payload)
                await self._mark_execution(
                    job_id, engine_name, EngineStatus.SUCCEEDED,
                    finished_at=_now(), duration_ms=dur_ms,
                    metrics={
                        "findings_count": payload.get("findings_count", 0),
                        "severity_counts": payload.get("severity_counts", {}),
                    },
                )
                completed += 1
                await self._set_progress(job_id, completed / total)
                return payload

            return _fn

        builder = WorkflowBuilder(f"job-{job_id}", name=project, max_parallelism=4)
        for engine_name, deps in build_workflow_dag(engines):
            builder.task(
                engine_name,
                await _make_task(engine_name),
                depends_on=deps,
                retry=RetryPolicy(max_attempts=1),
                continue_on_error=True,
            )
        spec = builder.build()
        self._orchestrator.register(spec)

        run: WorkflowRun = await self._orchestrator.run(spec.id, inputs=options)

        # 3. Failure bookkeeping for engines that raised.
        for tid, tr in run.results.items():
            if tr.status in (TaskStatus.FAILED,):
                await self._mark_execution(
                    job_id, tid, EngineStatus.FAILED,
                    finished_at=_now(), error=tr.error,
                    attempts=tr.attempts,
                )

        # 4. Generate the aggregated report.
        report_id = await self._generate_report(job_id, project, collected)

        # 5. Finalize job.
        async with self._db.session() as session:
            job = await session.get(AnalysisJob, job_id)
            if job is None:
                return
            job.finished_at = _now()
            job.run_id = run.id
            job.progress = 1.0
            any_failed = any(
                ee.status == EngineStatus.FAILED.value for ee in job.executions
            )
            job.status = (
                JobStatus.FAILED.value if any_failed and not collected
                else JobStatus.SUCCEEDED.value
            )
            if report_id:
                for r in job.results:
                    if r.engine == "__report__":
                        r.report_id = report_id

    # -------------------------------------------------- persistence helpers
    async def _mark_execution(
        self,
        job_id: UUID,
        engine: str,
        status: EngineStatus,
        *,
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
        duration_ms: float | None = None,
        error: str | None = None,
        attempts: int | None = None,
        metrics: dict | None = None,
    ) -> None:
        async with self._db.session() as session:
            row = await self._find_execution(session, job_id, engine)
            if row is None:
                row = EngineExecution(job_id=job_id, engine=engine)
                session.add(row)
            row.status = status.value
            if started_at:
                row.started_at = started_at
            if finished_at:
                row.finished_at = finished_at
            if duration_ms is not None:
                row.duration_ms = duration_ms
            if error is not None:
                row.error = error
            if attempts is not None:
                row.attempts = attempts
            if metrics is not None:
                row.metrics = metrics

    async def _find_execution(
        self, session: AsyncSession, job_id: UUID, engine: str
    ) -> EngineExecution | None:
        from sqlalchemy import select

        stmt = (
            select(EngineExecution)
            .where(EngineExecution.job_id == job_id, EngineExecution.engine == engine)
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def _set_progress(self, job_id: UUID, progress: float) -> None:
        async with self._db.session() as session:
            job = await session.get(AnalysisJob, job_id)
            if job is not None:
                job.progress = max(0.0, min(1.0, progress))

    async def _persist_result(
        self, job_id: UUID, engine: str, payload: dict[str, Any]
    ) -> None:
        async with self._db.session() as session:
            session.add(
                AnalysisResult(
                    job_id=job_id,
                    engine=engine,
                    summary=payload.get("summary", ""),
                    findings_count=int(payload.get("findings_count", 0)),
                    severity_counts=payload.get("severity_counts", {}),
                    data=payload.get("data", {}),
                )
            )

    # --------------------------------------------------- report aggregation
    async def _generate_report(
        self, job_id: UUID, project: str, collected: dict[str, dict[str, Any]]
    ) -> str | None:
        cov_payload = collected.get("coverage", {}).get("data")
        sec_payload = collected.get("security", {}).get("data")
        perf_payload = collected.get("performance", {}).get("data")

        coverage = None
        if cov_payload:
            coverage = CoverageData(
                percent=float(cov_payload.get("percent", 0.0)),
                lines_total=int(cov_payload.get("lines_total", 0)),
                lines_covered=int(cov_payload.get("lines_covered", 0)),
            )

        security = None
        if sec_payload:
            findings = []
            for i, item in enumerate(sec_payload.get("findings", []) or []):
                findings.append(
                    SecurityFinding(
                        id=str(item.get("id", f"F-{i}")),
                        title=str(item.get("title", "finding")),
                        severity=Severity(
                            str(item.get("severity", "info")).lower()
                        ),
                        file=item.get("file"),
                        line=item.get("line"),
                        description=str(item.get("description", "")),
                    )
                )
            security = SecurityData(findings=findings)

        performance = None
        if perf_payload:
            samples = [
                PerformanceSample(
                    label=str(s.get("label", "sample")),
                    p50_ms=float(s.get("p50_ms", 0.0)),
                    p95_ms=float(s.get("p95_ms", 0.0)),
                    p99_ms=float(s.get("p99_ms", 0.0)),
                )
                for s in (perf_payload.get("samples") or [])
            ]
            performance = PerformanceData(samples=samples)

        request = ReportRequest(
            project=project,
            title=f"Analysis Report — {project}",
            formats=[ReportFormat.HTML, ReportFormat.MARKDOWN, ReportFormat.JSON],
            coverage=coverage,
            security=security,
            performance=performance,
            ai_summary=False,
            metadata={"job_id": str(job_id)},
        )
        report = await self._report_engine.generate(request)

        # Store a pointer row so the API can locate the report.
        async with self._db.session() as session:
            session.add(
                AnalysisResult(
                    job_id=job_id,
                    engine="__report__",
                    summary=f"report {report.id}",
                    findings_count=0,
                    severity_counts={},
                    data={
                        "report_id": report.id,
                        "artifacts": [
                            {"format": a.format.value, "filename": a.filename,
                             "size_bytes": a.size_bytes}
                            for a in report.artifacts
                        ],
                    },
                    report_id=report.id,
                )
            )
        return report.id
