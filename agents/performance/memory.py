"""tracemalloc + RSS sampling based memory profiler."""
from __future__ import annotations

import asyncio
import os
import time
import tracemalloc
from datetime import datetime

from agents.performance.models import (
    MemoryAllocation,
    MemoryStats,
    PerfResult,
    PerfTask,
    PerfTaskKind,
)

try:  # pragma: no cover - optional dependency
    import resource  # POSIX only
except ImportError:  # pragma: no cover
    resource = None  # type: ignore[assignment]

try:  # pragma: no cover - optional dependency
    import psutil
except ImportError:  # pragma: no cover
    psutil = None  # type: ignore[assignment]


def _rss_bytes() -> int | None:
    if psutil is not None:
        try:
            return int(psutil.Process(os.getpid()).memory_info().rss)
        except Exception:  # pragma: no cover
            pass
    if resource is not None:
        ru = resource.getrusage(resource.RUSAGE_SELF)
        # macOS reports bytes, Linux reports kilobytes.
        return int(ru.ru_maxrss * (1 if _is_macos() else 1024))
    return None


def _is_macos() -> bool:
    import sys
    return sys.platform == "darwin"


class MemoryProfiler:
    async def profile(self, task: PerfTask) -> PerfResult:
        if task.callable is None:
            raise ValueError("PROFILE_MEMORY requires PerfTask.callable")

        started = datetime.utcnow()
        samples: list[tuple[float, int]] = []
        stop = asyncio.Event()

        async def sampler() -> None:
            t0 = time.perf_counter()
            while not stop.is_set():
                rss = _rss_bytes()
                if rss is not None:
                    samples.append((time.perf_counter() - t0, rss))
                try:
                    await asyncio.wait_for(
                        stop.wait(), timeout=task.memory_sample_interval_s,
                    )
                except asyncio.TimeoutError:
                    continue

        tracemalloc.start(25)
        sample_task = asyncio.create_task(sampler())
        try:
            result = task.callable(*task.args, **task.kwargs)
            if asyncio.iscoroutine(result):
                await result
        finally:
            current, peak = tracemalloc.get_traced_memory()
            snapshot = tracemalloc.take_snapshot()
            tracemalloc.stop()
            stop.set()
            await sample_task
        finished = datetime.utcnow()

        top: list[MemoryAllocation] = []
        for stat in snapshot.statistics("lineno")[: task.memory_top_n]:
            frame = stat.traceback[0]
            top.append(MemoryAllocation(
                file=frame.filename, line=frame.lineno,
                size_bytes=int(stat.size), count=int(stat.count),
            ))

        peak_rss = max((s for _, s in samples), default=None)
        return PerfResult(
            started_at=started, finished_at=finished,
            duration_s=(finished - started).total_seconds(),
            kind=PerfTaskKind.PROFILE_MEMORY,
            label=task.label or getattr(task.callable, "__qualname__", "callable"),
            memory=MemoryStats(
                peak_rss_bytes=peak_rss,
                peak_tracemalloc_bytes=int(peak),
                current_tracemalloc_bytes=int(current),
                samples=samples,
                top_allocations=top,
            ),
        )
