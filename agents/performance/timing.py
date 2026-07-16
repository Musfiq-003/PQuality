"""Timing / benchmark / execution-time helpers."""
from __future__ import annotations

import asyncio
import os
import statistics
import sys
import time
from datetime import datetime

from agents.performance.models import (
    BenchmarkResult,
    PerfResult,
    PerfTask,
    PerfTaskKind,
    ProcessResult,
    TimingStats,
)


def _stats(samples: list[float]) -> TimingStats:
    if not samples:
        return TimingStats(iterations=0, min_s=0, max_s=0, mean_s=0,
                           median_s=0, stdev_s=0, p95_s=0, total_s=0)
    ordered = sorted(samples)
    p95 = ordered[max(0, int(len(ordered) * 0.95) - 1)]
    return TimingStats(
        iterations=len(samples),
        min_s=min(samples), max_s=max(samples),
        mean_s=statistics.fmean(samples),
        median_s=statistics.median(samples),
        stdev_s=statistics.pstdev(samples) if len(samples) > 1 else 0.0,
        p95_s=p95, total_s=sum(samples),
        samples_s=samples,
    )


async def _invoke(task: PerfTask) -> tuple[float, object | None]:
    """Invoke the callable/coroutine once, returning (elapsed, result)."""
    if task.callable is None:
        raise ValueError("PerfTask.callable is required")
    start = time.perf_counter()
    result = task.callable(*task.args, **task.kwargs)
    if asyncio.iscoroutine(result):
        result = await result
    elapsed = time.perf_counter() - start
    return elapsed, result


class TimingRunner:
    async def run(self, task: PerfTask) -> PerfResult:
        started = datetime.utcnow()
        elapsed, _ = await _invoke(task)
        finished = datetime.utcnow()
        return PerfResult(
            started_at=started, finished_at=finished,
            duration_s=(finished - started).total_seconds(),
            kind=PerfTaskKind.TIME,
            label=task.label or _callable_name(task),
            timing=_stats([elapsed]),
        )


class BenchmarkRunner:
    async def run(self, task: PerfTask) -> PerfResult:
        started = datetime.utcnow()
        for _ in range(max(0, task.warmup)):
            await _invoke(task)
        samples: list[float] = []
        for _ in range(max(1, task.iterations)):
            elapsed, _ = await _invoke(task)
            samples.append(elapsed)
        finished = datetime.utcnow()
        timing = _stats(samples)
        ops = 1.0 / timing.mean_s if timing.mean_s > 0 else 0.0
        label = task.label or _callable_name(task)
        return PerfResult(
            started_at=started, finished_at=finished,
            duration_s=(finished - started).total_seconds(),
            kind=PerfTaskKind.BENCHMARK,
            label=label,
            timing=timing,
            benchmark=BenchmarkResult(label=label, ops_per_second=ops,
                                      timing=timing),
        )


class ProcessTimer:
    """Times an external process (`script` / `module` / `command`)."""

    async def run(self, task: PerfTask) -> PerfResult:
        cmd = _resolve_cmd(task)
        cwd = task.cwd or os.getcwd()
        env = {**os.environ, **task.env}
        started = datetime.utcnow()
        t0 = time.perf_counter()
        proc = await asyncio.create_subprocess_exec(
            *cmd, cwd=cwd, env=env,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            out, err = await asyncio.wait_for(
                proc.communicate(), timeout=task.timeout_s,
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise
        elapsed = time.perf_counter() - t0
        finished = datetime.utcnow()
        return PerfResult(
            started_at=started, finished_at=finished,
            duration_s=(finished - started).total_seconds(),
            kind=PerfTaskKind.TIME,
            label=task.label or " ".join(cmd),
            timing=_stats([elapsed]),
            process=ProcessResult(
                exit_code=proc.returncode or 0,
                stdout=out.decode(errors="replace"),
                stderr=err.decode(errors="replace"),
            ),
            metadata={"command": cmd},
        )


def _callable_name(task: PerfTask) -> str:
    fn = task.callable
    if fn is None:
        return "unknown"
    return getattr(fn, "__qualname__", None) or getattr(fn, "__name__", repr(fn))


def _resolve_cmd(task: PerfTask) -> list[str]:
    if task.command:
        return list(task.command)
    if task.script:
        return [sys.executable, task.script]
    if task.module:
        return [sys.executable, "-m", task.module]
    raise ValueError("Provide callable, script, module, or command")
