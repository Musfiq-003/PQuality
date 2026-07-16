"""Pydantic models for the PerformanceAgent."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field


class PerfTaskKind(str, Enum):
    PROFILE_CPU = "profile_cpu"
    PROFILE_MEMORY = "profile_memory"
    BENCHMARK = "benchmark"
    TIME = "time"
    RECOMMEND = "recommend"
    REPORT = "report"


class ReportFormat(str, Enum):
    MARKDOWN = "markdown"
    JSON = "json"


class PerfTask(BaseModel):
    """Input payload for a `PerformanceAgent` task."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    kind: PerfTaskKind = PerfTaskKind.TIME
    # Callable-based invocations
    callable: Callable[..., Any] | None = None
    args: tuple[Any, ...] = ()
    kwargs: dict[str, Any] = Field(default_factory=dict)
    label: str | None = None
    # Script-based invocations
    script: str | None = None  # path to a .py file
    module: str | None = None  # `python -m <module>`
    command: list[str] | None = None
    cwd: str | None = None
    env: dict[str, str] = Field(default_factory=dict)
    # Benchmark options
    iterations: int = 5
    warmup: int = 1
    # CPU profile options
    top_n: int = 25
    sort_by: str = "cumulative"   # cumulative | tottime | ncalls
    # Memory options
    memory_sample_interval_s: float = 0.05
    memory_top_n: int = 20
    # Timeout
    timeout_s: float = 300.0
    # RECOMMEND / REPORT
    perf_result: "PerfResult | None" = None
    max_recommendations: int = 15
    report_format: ReportFormat = ReportFormat.MARKDOWN


class TimingStats(BaseModel):
    iterations: int
    min_s: float
    max_s: float
    mean_s: float
    median_s: float
    stdev_s: float
    p95_s: float
    total_s: float
    samples_s: list[float] = Field(default_factory=list)


class CpuHotspot(BaseModel):
    function: str
    file: str | None = None
    line: int | None = None
    ncalls: int = 0
    tottime_s: float = 0.0
    cumtime_s: float = 0.0
    percall_s: float = 0.0


class MemoryAllocation(BaseModel):
    file: str
    line: int | None = None
    size_bytes: int
    count: int


class MemoryStats(BaseModel):
    peak_rss_bytes: int | None = None
    peak_tracemalloc_bytes: int | None = None
    current_tracemalloc_bytes: int | None = None
    samples: list[tuple[float, int]] = Field(default_factory=list)  # (t, rss)
    top_allocations: list[MemoryAllocation] = Field(default_factory=list)


class BenchmarkResult(BaseModel):
    label: str
    ops_per_second: float
    timing: TimingStats


class ProcessResult(BaseModel):
    exit_code: int
    stdout: str = ""
    stderr: str = ""


class PerfResult(BaseModel):
    """Aggregate result of a performance task."""
    started_at: datetime
    finished_at: datetime
    duration_s: float
    kind: PerfTaskKind
    label: str
    timing: TimingStats | None = None
    benchmark: BenchmarkResult | None = None
    cpu_hotspots: list[CpuHotspot] = Field(default_factory=list)
    memory: MemoryStats | None = None
    process: ProcessResult | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RecommendationPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PerfRecommendation(BaseModel):
    title: str
    priority: RecommendationPriority
    detail: str
    evidence: str | None = None
    suggested_actions: list[str] = Field(default_factory=list)
    source: str = "heuristic"  # heuristic | ai


class PerfReport(BaseModel):
    format: ReportFormat
    content: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)


PerfTask.model_rebuild()
