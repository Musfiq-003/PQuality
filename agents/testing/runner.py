"""Pytest runner: parallel execution + JSON report parsing."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.testing.models import FailureRecord, TestOutcome, TestRunResult, TestingTask


class PytestRunner:
    """Runs `pytest` as a subprocess and parses its JSON report.

    Parallelism is enabled via `pytest-xdist` (`-n <N>` / `-n auto`).
    JSON output requires `pytest-json-report`; if absent, we fall back to
    parsing exit code + stdout.
    """

    def __init__(self, *, python: str | None = None,
                 default_args: list[str] | None = None) -> None:
        self.python = python or "python"
        self.default_args = list(default_args or [])

    async def run(self, task: TestingTask) -> TestRunResult:
        report_path = Path(tempfile.mkstemp(prefix="pytest-", suffix=".json")[1])
        try:
            cmd = self._build_command(task, report_path)
            env = {**os.environ, **task.env}
            started = datetime.now(timezone.utc)

            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=task.cwd,
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout_b, stderr_b = await proc.communicate()
            finished = datetime.now(timezone.utc)

            result = TestRunResult(
                exit_code=proc.returncode or 0,
                started_at=started,
                finished_at=finished,
                duration_s=(finished - started).total_seconds(),
                stdout=stdout_b.decode("utf-8", errors="replace"),
                stderr=stderr_b.decode("utf-8", errors="replace"),
                command=cmd,
            )
            self._merge_json_report(report_path, result)
            if task.coverage:
                self._merge_coverage(task.cwd, result)
            return result
        finally:
            report_path.unlink(missing_ok=True)

    # ------------------------------------------------------------------ command
    def _build_command(self, task: TestingTask, report_path: Path) -> list[str]:
        cmd: list[str] = [self.python, "-m", "pytest", *self.default_args]
        cmd += task.paths or ["."]
        if task.keyword:
            cmd += ["-k", task.keyword]
        if task.markers:
            cmd += ["-m", task.markers]

        if task.parallel and self._has_module("xdist"):
            cmd += ["-n", str(task.parallel)]

        if self._has_module("pytest_jsonreport"):
            cmd += [
                "--json-report",
                f"--json-report-file={report_path}",
                "--json-report-omit=collectors",
            ]

        if task.coverage and self._has_module("pytest_cov"):
            cmd += ["--cov", "--cov-report=json"]

        cmd += list(task.pytest_args)
        return cmd

    @staticmethod
    def _has_module(name: str) -> bool:
        import importlib.util
        return importlib.util.find_spec(name) is not None

    # ---------------------------------------------------------------- parsing
    @staticmethod
    def _merge_json_report(path: Path, result: TestRunResult) -> None:
        if not path.exists() or path.stat().st_size == 0:
            return
        try:
            data: dict[str, Any] = json.loads(path.read_text())
        except json.JSONDecodeError:
            return

        summary = data.get("summary", {}) or {}
        result.total = int(summary.get("total", 0))
        result.passed = int(summary.get("passed", 0))
        result.failed = int(summary.get("failed", 0))
        result.errors = int(summary.get("error", 0))
        result.skipped = int(summary.get("skipped", 0))
        result.xfailed = int(summary.get("xfailed", 0))
        result.xpassed = int(summary.get("xpassed", 0))

        failures: list[FailureRecord] = []
        for t in data.get("tests", []) or []:
            outcome = t.get("outcome", "")
            if outcome not in ("failed", "error"):
                continue
            call = t.get("call") or t.get("setup") or {}
            crash = (call.get("crash") or {}) if isinstance(call, dict) else {}
            failures.append(FailureRecord(
                nodeid=t.get("nodeid", ""),
                outcome=(TestOutcome.ERROR if outcome == "error"
                         else TestOutcome.FAILED),
                duration_s=float(t.get("duration", 0.0) or 0.0),
                message=crash.get("message"),
                traceback=call.get("longrepr") if isinstance(call, dict) else None,
                file=crash.get("path"),
                line=crash.get("lineno"),
            ))
        result.failures = failures

    @staticmethod
    def _merge_coverage(cwd: str | None, result: TestRunResult) -> None:
        cov_path = Path(cwd or ".") / "coverage.json"
        if not cov_path.exists():
            return
        try:
            result.coverage = json.loads(cov_path.read_text())
        except json.JSONDecodeError:
            return
