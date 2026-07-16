"""Heuristic + AI-powered performance recommendations."""
from __future__ import annotations

from agents.performance.models import (
    PerfRecommendation,
    PerfResult,
    RecommendationPriority,
)

try:  # pragma: no cover - optional dependency
    from llm.gateway import LLMGateway
except Exception:  # pragma: no cover
    LLMGateway = None  # type: ignore[assignment]


_PROMPT = """You are a senior performance engineer. Given the profiling
summary below, produce up to {n} concrete recommendations. Focus on the
biggest wins first. Respond as a Markdown list; each item has:
- **Priority** (low/medium/high/critical)
- **Title** — one sentence
- **Why** — evidence from the profile
- **How** — concrete steps or code patterns

Profile summary:
{summary}
"""


def _mb(n: int | None) -> str:
    if n is None:
        return "?"
    return f"{n / (1024 * 1024):.1f} MB"


def _profile_summary(result: PerfResult) -> str:
    lines = [f"- Task: {result.label} ({result.kind.value})",
             f"- Wall time: {result.duration_s:.4f}s"]
    if result.timing:
        t = result.timing
        lines.append(
            f"- Timing: mean={t.mean_s:.4f}s median={t.median_s:.4f}s "
            f"p95={t.p95_s:.4f}s stdev={t.stdev_s:.4f}s iters={t.iterations}"
        )
    if result.benchmark:
        lines.append(f"- Throughput: {result.benchmark.ops_per_second:.2f} ops/s")
    if result.cpu_hotspots:
        lines.append("- Top CPU hotspots:")
        for h in result.cpu_hotspots[:8]:
            lines.append(
                f"  * {h.function} ({h.file}:{h.line}) "
                f"cum={h.cumtime_s:.4f}s tot={h.tottime_s:.4f}s "
                f"ncalls={h.ncalls}"
            )
    if result.memory:
        m = result.memory
        lines.append(
            f"- Memory: peak_rss={_mb(m.peak_rss_bytes)} "
            f"peak_tracemalloc={_mb(m.peak_tracemalloc_bytes)}"
        )
        for a in m.top_allocations[:5]:
            lines.append(
                f"  * {a.file}:{a.line} — {_mb(a.size_bytes)} "
                f"({a.count} allocs)"
            )
    return "\n".join(lines)


class HeuristicRecommender:
    def recommend(
        self, result: PerfResult, max_recommendations: int = 15,
    ) -> list[PerfRecommendation]:
        recs: list[PerfRecommendation] = []

        # Timing variance
        if result.timing and result.timing.iterations > 2:
            t = result.timing
            if t.mean_s > 0 and (t.stdev_s / t.mean_s) > 0.30:
                recs.append(PerfRecommendation(
                    title="High run-to-run variance",
                    priority=RecommendationPriority.MEDIUM,
                    detail=(
                        f"Stdev is {t.stdev_s / t.mean_s * 100:.0f}% of mean "
                        "— results are noisy. Pin CPU frequency, close "
                        "background apps, and increase iterations/warmup."
                    ),
                    evidence=f"mean={t.mean_s:.4f}s stdev={t.stdev_s:.4f}s",
                    suggested_actions=[
                        "Increase `iterations` (e.g. 20+) and `warmup` (>=3).",
                        "Run benchmarks with a warm JIT/cache.",
                    ],
                ))
            if t.p95_s > 2 * t.median_s and t.median_s > 0:
                recs.append(PerfRecommendation(
                    title="Long-tail latency (p95 ≫ median)",
                    priority=RecommendationPriority.HIGH,
                    detail=(
                        "p95 is more than 2× the median — GC pauses, cold "
                        "caches or lock contention are likely."
                    ),
                    evidence=f"p95={t.p95_s:.4f}s median={t.median_s:.4f}s",
                    suggested_actions=[
                        "Profile a slow iteration in isolation.",
                        "Check for I/O, GC, or lock waits during the tail.",
                    ],
                ))

        # CPU hotspots
        for h in result.cpu_hotspots[:5]:
            share = 0.0
            if result.duration_s > 0:
                share = h.cumtime_s / result.duration_s
            if share >= 0.5:
                prio = RecommendationPriority.CRITICAL
            elif share >= 0.25:
                prio = RecommendationPriority.HIGH
            elif share >= 0.10:
                prio = RecommendationPriority.MEDIUM
            else:
                continue
            recs.append(PerfRecommendation(
                title=f"Hot function: {h.function}",
                priority=prio,
                detail=(
                    f"`{h.function}` accounts for ~{share * 100:.1f}% of "
                    f"cumulative time ({h.cumtime_s:.4f}s over {h.ncalls} calls)."
                ),
                evidence=f"{h.file}:{h.line}",
                suggested_actions=[
                    "Reduce call count via caching/memoization or batching.",
                    "Move heavy work to a vectorized / native library.",
                    "Consider algorithmic improvements before micro-opts.",
                ],
            ))

        # Memory
        m = result.memory
        if m and m.peak_tracemalloc_bytes and m.peak_tracemalloc_bytes > 100 * 1024 ** 2:
            recs.append(PerfRecommendation(
                title="High peak Python allocation",
                priority=RecommendationPriority.HIGH,
                detail=(
                    f"Peak tracemalloc = {_mb(m.peak_tracemalloc_bytes)}. "
                    "Look for unbounded lists, large intermediate objects, "
                    "or accidental duplication."
                ),
                evidence=f"top: {m.top_allocations[0].file}:"
                         f"{m.top_allocations[0].line}"
                if m.top_allocations else None,
                suggested_actions=[
                    "Stream / chunk large inputs instead of loading fully.",
                    "Use generators, `__slots__`, or NumPy arrays where possible.",
                    "Free references explicitly in long-lived scopes.",
                ],
            ))
        if m and m.current_tracemalloc_bytes and m.peak_tracemalloc_bytes \
                and m.current_tracemalloc_bytes > 0.75 * m.peak_tracemalloc_bytes:
            recs.append(PerfRecommendation(
                title="Possible memory retention / leak",
                priority=RecommendationPriority.HIGH,
                detail=(
                    "Memory did not drop meaningfully after the task "
                    f"({_mb(m.current_tracemalloc_bytes)} still held vs "
                    f"peak {_mb(m.peak_tracemalloc_bytes)})."
                ),
                suggested_actions=[
                    "Check module-level caches and singletons.",
                    "Use `tracemalloc.compare_to()` between snapshots.",
                ],
            ))

        # Throughput headline
        if result.benchmark and result.benchmark.ops_per_second < 1000 \
                and result.benchmark.timing.mean_s > 0.001:
            recs.append(PerfRecommendation(
                title="Low throughput baseline",
                priority=RecommendationPriority.LOW,
                detail=(
                    f"~{result.benchmark.ops_per_second:.1f} ops/s. If this "
                    "is a hot path, target the top CPU hotspot first."
                ),
            ))

        prio_order = {
            RecommendationPriority.CRITICAL: 0,
            RecommendationPriority.HIGH: 1,
            RecommendationPriority.MEDIUM: 2,
            RecommendationPriority.LOW: 3,
        }
        recs.sort(key=lambda r: prio_order[r.priority])
        return recs[:max_recommendations]


class AIRecommender:
    def __init__(self, gateway: "LLMGateway | None" = None,
                 model: str | None = None) -> None:
        self.gateway = gateway
        self.model = model

    async def recommend(
        self, result: PerfResult, max_recommendations: int = 10,
    ) -> list[PerfRecommendation]:
        if self.gateway is None:
            return []
        prompt = _PROMPT.format(n=max_recommendations,
                                summary=_profile_summary(result))
        try:
            text = await _call_gateway(self.gateway, prompt, self.model)
        except Exception as exc:  # pragma: no cover
            return [PerfRecommendation(
                title="AI recommendations unavailable",
                priority=RecommendationPriority.LOW,
                detail=f"LLM call failed: {exc}",
                source="ai",
            )]
        return [PerfRecommendation(
            title="AI-generated recommendations",
            priority=RecommendationPriority.MEDIUM,
            detail=text.strip() or "(no output)",
            source="ai",
        )]


async def _call_gateway(gateway: object, prompt: str, model: str | None) -> str:
    for method in ("complete", "chat", "generate", "acomplete"):
        fn = getattr(gateway, method, None)
        if fn is None:
            continue
        kwargs = {"model": model} if model else {}
        result = fn(prompt, **kwargs)
        if hasattr(result, "__await__"):
            result = await result
        if isinstance(result, str):
            return result
        for attr in ("text", "content", "output"):
            v = getattr(result, attr, None)
            if isinstance(v, str):
                return v
        if isinstance(result, dict):
            for k in ("text", "content", "output"):
                if isinstance(result.get(k), str):
                    return result[k]
    raise RuntimeError("No compatible completion method on LLM gateway")
