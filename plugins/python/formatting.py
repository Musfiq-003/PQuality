"""Formatting engine: ruff format (primary) with a black fallback."""
from __future__ import annotations

from pathlib import Path

from plugins.python.utils import ToolResult, ToolNotFoundError, run_tool


class RuffFormatter:
    def __init__(self, *, config: str | Path | None = None) -> None:
        self._config = str(config) if config else None

    def format(self, path: str | Path = ".", *, check: bool = False) -> ToolResult:
        args = ["format", str(path)]
        if check:
            args.append("--check")
        if self._config:
            args.extend(["--config", self._config])
        try:
            return run_tool("ruff", args)
        except ToolNotFoundError:
            return _black(path, check=check)


def _black(path: str | Path, *, check: bool) -> ToolResult:
    args = [str(path)]
    if check:
        args.append("--check")
    return run_tool("black", args)
