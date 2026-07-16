"""cProfile-based CPU profiler."""
from __future__ import annotations

import asyncio
import cProfile
import pstats
from datetime import datetime
from io import StringIO

from agents.performance.models import (
    CpuHotspot,
    PerfResult,
    PerfTask,
    PerfTaskKind,
)


class CpuProfiler:
    async def profile(self, task: PerfTask) -> PerfResult:
        if task.callable is None:
            raise ValueError("PROFILE_CPU requires PerfTask.callable")
        started = datetime.utcnow()
        profiler = cProfile.Profile()

        async def _run() -> object:
            result = task.callable(*task.args, **task.kwargs)
            if asyncio.iscoroutine(result):
                result = await result
            return result

        profiler.enable()
        try:
            await _run()
        finally:
            profiler.disable()
        finished = datetime.utcnow()

        stats = pstats.Stats(profiler)
        try:
            stats.sort_stats(task.sort_by)
        except (KeyError, TypeError):
            stats.sort_stats("cumulative")

        hotspots: list[CpuHotspot] = []
        entries = list(stats.stats.items())
        # pstats sort_stats has already reordered; slice top_n.
        # Iterate via sorted stats output to preserve order:
        buf = StringIO()
        stats.stream = buf
        stats.print_stats(task.top_n)
        # Parse (file, line, func) -> metrics from stats.stats
        # by walking `stats.fcn_list` when set, else fall back to entries.
        ordered = getattr(stats, "fcn_list", None) or [k for k, _ in entries]
        for key in ordered[: task.top_n]:
            file, line, func = key
            ncalls, _prim, tottime, cumtime, _ = stats.stats[key]
            hotspots.append(CpuHotspot(
                function=func, file=file, line=line,
                ncalls=int(ncalls), tottime_s=float(tottime),
                cumtime_s=float(cumtime),
                percall_s=(float(tottime) / ncalls) if ncalls else 0.0,
            ))

        return PerfResult(
            started_at=started, finished_at=finished,
            duration_s=(finished - started).total_seconds(),
            kind=PerfTaskKind.PROFILE_CPU,
            label=task.label or getattr(task.callable, "__qualname__", "callable"),
            cpu_hotspots=hotspots,
            metadata={"sort_by": task.sort_by,
                      "raw_stats_preview": buf.getvalue()[:4000]},
        )
