"""Coverage engine: coverage.py wrapper producing structured JSON."""
from __future__ import annotations

import json
from pathlib import Path

from plugins.python.utils import ToolResult, run_tool


class CoverageRunner:
    """Run tests under coverage.py and return the JSON report."""

    def __init__(self, *, source: list[str] | None = None) -> None:
        self._source = source or ["."]

    def run(
        self,
        test_path: str | Path = ".",
        *,
        pytest_args: list[str] | None = None,
        report_path: str | Path = ".coverage.json",
        timeout: float = 900.0,
    ) -> ToolResult:
        pytest_args = pytest_args or []
        run_args = [
            "run",
            "--source",
            ",".join(self._source),
            "-m",
            "pytest",
            str(test_path),
            *pytest_args,
        ]
        run_result = run_tool("coverage", run_args, timeout=timeout)
        if not run_result.ok and run_result.returncode not in (0, 1, 5):
            # 1 = failed tests but coverage collected; 5 = no tests collected
            return run_result

        report = run_tool(
            "coverage",
            ["json", "-o", str(report_path)],
            timeout=60,
        )
        data = None
        p = Path(report_path)
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                data = None
        return ToolResult(
            tool="coverage",
            ok=report.ok and data is not None,
            returncode=report.returncode,
            stdout=report.stdout,
            stderr=report.stderr,
            duration_ms=run_result.duration_ms + report.duration_ms,
            data=data,
        )
