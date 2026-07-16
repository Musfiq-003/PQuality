"""Parallel pytest runner with structured result parsing."""
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from engines.testing.models import RunRequest, RunResult, TestCase, TestOutcome


def _has(mod: str) -> bool:
    return importlib.util.find_spec(mod) is not None


class ParallelPytestRunner:
    """Runs `pytest` in a subprocess, enabling parallelism via `pytest-xdist`.

    Prefers `pytest-json-report` for structured parsing; falls back to
    stdout scraping when absent.
    """

    def __init__(self, *, default_args: list[str] | None = None) -> None:
        self.default_args = list(default_args or [])

    async def run(self, req: RunRequest) -> RunResult:
        report_path = Path(tempfile.mkstemp(prefix="pytest-", suffix=".json")[1])
        run_id = uuid.uuid4().hex
        try:
            cmd = self._build_command(req, report_path)
            env = {**os.environ, **req.env}
            started = datetime.now(timezone.utc)
            proc = await asyncio.create_subprocess_exec(
                *cmd, cwd=req.cwd, env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout_b, stderr_b = await asyncio.wait_for(
                    proc.communicate(), timeout=req.timeout_s,
                )
            except asyncio.TimeoutError:
                proc.kill()
                stdout_b, stderr_b = await proc.communicate()
                finished = datetime.now(timezone.utc)
                return RunResult(
                    run_id=run_id, exit_code=124, command=cmd,
                    started_at=started, finished_at=finished,
                    duration_s=(finished - started).total_seconds(),
                    stdout=stdout_b.decode("utf-8", errors="replace"),
                    stderr=(stderr_b.decode("utf-8", errors="replace")
                            + "\n[engine] timeout"),
                    metadata={"timeout": True, **req.tags},
                )
            finished = datetime.now(timezone.utc)

            result = RunResult(
                run_id=run_id,
                exit_code=proc.returncode or 0,
                started_at=started, finished_at=finished,
                duration_s=(finished - started).total_seconds(),
                command=cmd,
                stdout=stdout_b.decode("utf-8", errors="replace"),
                stderr=stderr_b.decode("utf-8", errors="replace"),
                metadata=dict(req.tags),
            )
            self._merge_json(report_path, result)
            if req.coverage:
                self._merge_coverage(req.cwd, result)
            return result
        finally:
            report_path.unlink(missing_ok=True)

    # ---------------------------------------------------------- command build
    def _build_command(self, req: RunRequest, report_path: Path) -> list[str]:
        py = req.python or "python"
        cmd: list[str] = [py, "-m", "pytest", *self.default_args, *req.paths]
        if req.keyword:
            cmd += ["-k", req.keyword]
        if req.markers:
            cmd += ["-m", req.markers]

        if req.parallel and _has("xdist"):
            cmd += ["-n", str(req.parallel)]

        if _has("pytest_jsonreport"):
            cmd += [
                "--json-report",
                f"--json-report-file={report_path}",
                "--json-report-omit=collectors",
            ]

        if req.coverage and _has("pytest_cov"):
            cmd += ["--cov", "--cov-report=json"]

        cmd += list(req.extra_args)
        return cmd

    # ------------------------------------------------------------- parsing
    @staticmethod
    def _merge_json(path: Path, result: RunResult) -> None:
        if not path.exists() or path.stat().st_size == 0:
            return
        try:
            data: dict[str, Any] = json.loads(path.read_text())
        except json.JSONDecodeError:
            return
        s = data.get("summary", {}) or {}
        result.total = int(s.get("total", 0))
        result.passed = int(s.get("passed", 0))
        result.failed = int(s.get("failed", 0))
        result.errors = int(s.get("error", 0))
        result.skipped = int(s.get("skipped", 0))
        result.xfailed = int(s.get("xfailed", 0))
        result.xpassed = int(s.get("xpassed", 0))

        cases: list[TestCase] = []
        for t in data.get("tests", []) or []:
            outcome = t.get("outcome") or "passed"
            try:
                oc = TestOutcome(outcome)
            except ValueError:
                oc = TestOutcome.ERROR
            call = t.get("call") or t.get("setup") or {}
            crash = (call.get("crash") or {}) if isinstance(call, dict) else {}
            cases.append(TestCase(
                nodeid=t.get("nodeid", ""),
                outcome=oc,
                duration_s=float(t.get("duration", 0.0) or 0.0),
                file=crash.get("path") or t.get("file"),
                line=crash.get("lineno") or t.get("lineno"),
                message=crash.get("message"),
                traceback=call.get("longrepr") if isinstance(call, dict) else None,
            ))
        result.cases = cases

    @staticmethod
    def _merge_coverage(cwd: str | None, result: RunResult) -> None:
        cov = Path(cwd or ".") / "coverage.json"
        if not cov.exists():
            return
        try:
            result.coverage = json.loads(cov.read_text())
        except json.JSONDecodeError:
            return
