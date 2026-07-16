"""Testing engine: pytest wrapper returning structured results."""
from __future__ import annotations

from pathlib import Path

from plugins.python.utils import ToolResult, run_tool


class PytestRunner:
    """Thin wrapper around `pytest` producing structured summary output."""

    def __init__(self, *, extra_args: list[str] | None = None) -> None:
        self._extra_args = extra_args or []

    def run(
        self,
        path: str | Path = ".",
        *,
        pattern: str | None = None,
        markers: str | None = None,
        junit_xml: str | Path | None = None,
        timeout: float = 600.0,
    ) -> ToolResult:
        args = [str(path), "-q", "--no-header"]
        if pattern:
            args.extend(["-k", pattern])
        if markers:
            args.extend(["-m", markers])
        if junit_xml:
            args.extend([f"--junitxml={junit_xml}"])
        args.extend(self._extra_args)
        return run_tool("pytest", args, timeout=timeout)
