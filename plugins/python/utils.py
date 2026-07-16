"""Shared subprocess helpers for tool wrappers."""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ToolResult:
    tool: str
    ok: bool
    returncode: int
    stdout: str
    stderr: str
    duration_ms: float
    data: Any = None

    def to_dict(self) -> dict:
        return {
            "tool": self.tool,
            "ok": self.ok,
            "returncode": self.returncode,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "duration_ms": self.duration_ms,
            "data": self.data,
        }


class ToolNotFoundError(RuntimeError):
    pass


def which_or_raise(binary: str) -> str:
    path = shutil.which(binary)
    if not path:
        raise ToolNotFoundError(f"required binary not found on PATH: {binary}")
    return path


def run_tool(
    tool: str,
    args: list[str],
    *,
    cwd: str | Path | None = None,
    timeout: float = 300.0,
    parse_json: bool = False,
) -> ToolResult:
    import time

    binary = which_or_raise(tool)
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            [binary, *args],
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as e:
        return ToolResult(
            tool=tool,
            ok=False,
            returncode=-1,
            stdout=e.stdout or "",
            stderr=f"timeout after {timeout}s",
            duration_ms=(time.perf_counter() - started) * 1000,
        )

    duration_ms = (time.perf_counter() - started) * 1000
    data: Any = None
    if parse_json and proc.stdout.strip():
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            data = None
    return ToolResult(
        tool=tool,
        ok=proc.returncode == 0,
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
        duration_ms=duration_ms,
        data=data,
    )
