"""Linting engine: ruff wrapper (JSON output)."""
from __future__ import annotations

from pathlib import Path

from plugins.python.utils import ToolResult, run_tool


class RuffLinter:
    def __init__(self, *, config: str | Path | None = None) -> None:
        self._config = str(config) if config else None

    def lint(
        self,
        path: str | Path = ".",
        *,
        fix: bool = False,
        select: list[str] | None = None,
        ignore: list[str] | None = None,
    ) -> ToolResult:
        args = ["check", str(path), "--output-format", "json"]
        if fix:
            args.append("--fix")
        if select:
            args.extend(["--select", ",".join(select)])
        if ignore:
            args.extend(["--ignore", ",".join(ignore)])
        if self._config:
            args.extend(["--config", self._config])
        return run_tool("ruff", args, parse_json=True)
