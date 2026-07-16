"""Shared subprocess helpers for security scanners."""
from __future__ import annotations

import asyncio
import shutil


async def run_cmd(
    cmd: list[str], cwd: str, env: dict[str, str], timeout_s: float,
) -> tuple[str, str, int]:
    proc = await asyncio.create_subprocess_exec(
        *cmd, cwd=cwd, env=env,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    return (
        out.decode(errors="replace"),
        err.decode(errors="replace"),
        proc.returncode or 0,
    )


def which(program: str) -> str | None:
    return shutil.which(program)
