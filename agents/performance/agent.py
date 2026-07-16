"""`PerformanceAgent` — CPU/memory profiling, benchmarks, recommendations."""
from __future__ import annotations

from typing import Any

from agents.framework import (
    Agent,
    AgentConfig,
    AgentContext,
    Executor,
    HealthStatus,
    RetryPolicy,
)
from agents.performance.cpu import CpuProfiler
from agents.performance.memory import MemoryProfiler
from agents.performance.models import (
    PerfResult,
    PerfTask,
    PerfTaskKind,
)
from agents.performance.recommender import AIRecommender, HeuristicRecommender
from agents.performance.reporter import PerfReporter
from agents.performance.store import InMemoryPerfStore, PerfStore
from agents.performance.timing import (
    BenchmarkRunner,
    ProcessTimer,
    TimingRunner,
)

try:  # pragma: no cover - optional dependency
    from llm.gateway import LLMGateway
except Exception:  # pragma: no cover
    LLMGateway = None  # type: ignore[assignment]


class _PerfExecutor(Executor):
    def __init__(self, agent_ref: "PerformanceAgent") -> None:
        self._agent = agent_ref

    async def execute(self, ctx: AgentContext) -> Any:
        payload = ctx.task.input
        task = payload if isinstance(payload, PerfTask) \
            else PerfTask.model_validate(payload or {})

        ctx.logger.info("perf.task", kind=task.kind.value)
        agent = self._agent
        run_id = ctx.task.id

        if task.kind is PerfTaskKind.TIME:
            if task.callable is None:
                result = await agent.process_timer.run(task)
            else:
                result = await agent.timing_runner.run(task)
            return await agent._finalize(run_id, task, result, ctx)

        if task.kind is PerfTaskKind.BENCHMARK:
            result = await agent.benchmark_runner.run(task)
            return await agent._finalize(run_id, task, result, ctx)

        if task.kind is PerfTaskKind.PROFILE_CPU:
            result = await agent.cpu_profiler.profile(task)
            return await agent._finalize(run_id, task, result, ctx)

        if task.kind is PerfTaskKind.PROFILE_MEMORY:
            result = await agent.memory_profiler.profile(task)
            return await agent._finalize(run_id, task, result, ctx)

        if task.kind is PerfTaskKind.RECOMMEND:
            result = await _resolve_result(task, ctx)
            recs = agent.heuristic.recommend(result, task.max_recommendations)
            recs += await agent.ai.recommend(result, task.max_recommendations)
            await agent.store.save_recommendations(run_id, recs)
            return {"recommendations": recs}

        if task.kind is PerfTaskKind.REPORT:
            result = await _resolve_result(task, ctx)
            recs = agent.heuristic.recommend(result, task.max_recommendations)
            recs += await agent.ai.recommend(result, task.max_recommendations)
            report = agent.reporter.render(
                result=result, recommendations=recs,
                format=task.report_format, run_id=run_id,
            )
            await agent.store.save_report(run_id, report)
            return {"report": report, "recommendations": recs}

        raise ValueError(f"Unknown perf task kind: {task.kind}")


async def _resolve_result(task: PerfTask, ctx: AgentContext) -> PerfResult:
    if task.perf_result is not None:
        return task.perf_result
    memo = await ctx.recall(f"perf:{ctx.task.id}")
    if memo:
        return PerfResult.model_validate(memo)
    raise ValueError(
        "perf_result is required (or run a profiling task first in the same context)"
    )


class PerformanceAgent(Agent):
    """Agent that profiles CPU/memory, benchmarks, and recommends fixes."""

    def __init__(
        self,
        config: AgentConfig,
        *,
        timing_runner: TimingRunner | None = None,
        benchmark_runner: BenchmarkRunner | None = None,
        process_timer: ProcessTimer | None = None,
        cpu_profiler: CpuProfiler | None = None,
        memory_profiler: MemoryProfiler | None = None,
        heuristic: HeuristicRecommender | None = None,
        ai: AIRecommender | None = None,
        reporter: PerfReporter | None = None,
        store: PerfStore | None = None,
        **agent_kwargs: Any,
    ) -> None:
        self.timing_runner = timing_runner or TimingRunner()
        self.benchmark_runner = benchmark_runner or BenchmarkRunner()
        self.process_timer = process_timer or ProcessTimer()
        self.cpu_profiler = cpu_profiler or CpuProfiler()
        self.memory_profiler = memory_profiler or MemoryProfiler()
        self.heuristic = heuristic or HeuristicRecommender()
        self.ai = ai or AIRecommender()
        self.reporter = reporter or PerfReporter()
        self.store = store or InMemoryPerfStore()
        super().__init__(config, executor=_PerfExecutor(self), **agent_kwargs)
        self._register_health_checks()

    async def _finalize(
        self, run_id: str, task: PerfTask, result: PerfResult, ctx: AgentContext,
    ) -> dict[str, Any]:
        await self.store.save_result(run_id, result)
        recs = self.heuristic.recommend(result, task.max_recommendations)
        recs += await self.ai.recommend(result, task.max_recommendations)
        await self.store.save_recommendations(run_id, recs)
        report = self.reporter.render(
            result=result, recommendations=recs,
            format=task.report_format, run_id=run_id,
        )
        await self.store.save_report(run_id, report)
        await ctx.remember(f"perf:{run_id}", result.model_dump(mode="json"),
                           "perf_result")
        return {"result": result, "recommendations": recs, "report": report}

    def _register_health_checks(self) -> None:
        import importlib.util

        async def tracemalloc_ok() -> tuple[HealthStatus, str]:
            return HealthStatus.HEALTHY, "tracemalloc available (stdlib)"

        async def cprofile_ok() -> tuple[HealthStatus, str]:
            return HealthStatus.HEALTHY, "cProfile available (stdlib)"

        async def psutil_ok() -> tuple[HealthStatus, str]:
            found = importlib.util.find_spec("psutil") is not None
            return (
                (HealthStatus.HEALTHY, "psutil available") if found
                else (HealthStatus.DEGRADED,
                      "psutil missing — RSS falls back to resource")
            )

        self.health.register("tracemalloc", tracemalloc_ok)
        self.health.register("cProfile", cprofile_ok)
        self.health.register("psutil", psutil_ok)


def build_performance_agent(
    *,
    gateway: "LLMGateway | None" = None,
    store: PerfStore | None = None,
    name: str = "performance-agent",
    timeout_s: float | None = 900.0,
    retry: RetryPolicy | None = None,
) -> PerformanceAgent:
    return PerformanceAgent(
        AgentConfig(
            name=name,
            description="CPU/memory profiling, benchmarking and AI-driven "
                        "performance recommendations.",
            timeout_s=timeout_s,
            retry=retry or RetryPolicy(max_attempts=1),
        ),
        ai=AIRecommender(gateway=gateway),
        store=store or InMemoryPerfStore(),
    )
