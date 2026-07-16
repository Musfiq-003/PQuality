"""Render PerfResult + recommendations as Markdown or JSON."""
from __future__ import annotations

import json
from datetime import datetime

from agents.performance.models import (
    PerfRecommendation,
    PerfReport,
    PerfResult,
    ReportFormat,
)


def _mb(n: int | None) -> str:
    if n is None:
        return "n/a"
    return f"{n / (1024 * 1024):.2f} MB"


class PerfReporter:
    def render(
        self,
        *,
        result: PerfResult,
        recommendations: list[PerfRecommendation],
        format: ReportFormat = ReportFormat.MARKDOWN,
        run_id: str | None = None,
    ) -> PerfReport:
        if format is ReportFormat.JSON:
            content = json.dumps({
                "run_id": run_id,
                "result": result.model_dump(mode="json"),
                "recommendations": [r.model_dump(mode="json")
                                    for r in recommendations],
            }, indent=2, default=str)
        else:
            content = self._markdown(result, recommendations, run_id)
        return PerfReport(format=format, content=content,
                          generated_at=datetime.utcnow())

    def _markdown(
        self, result: PerfResult, recs: list[PerfRecommendation],
        run_id: str | None,
    ) -> str:
        lines = [
            f"# Performance Report{f' — {run_id}' if run_id else ''}",
            "",
            f"- Task: **{result.label}** ({result.kind.value})",
            f"- Wall time: {result.duration_s:.4f}s",
        ]
        if result.timing:
            t = result.timing
            lines += [
                "",
                "## Timing",
                "",
                "| Metric | Value |",
                "|---|---|",
                f"| Iterations | {t.iterations} |",
                f"| Mean       | {t.mean_s * 1000:.3f} ms |",
                f"| Median     | {t.median_s * 1000:.3f} ms |",
                f"| Min        | {t.min_s * 1000:.3f} ms |",
                f"| Max        | {t.max_s * 1000:.3f} ms |",
                f"| p95        | {t.p95_s * 1000:.3f} ms |",
                f"| Stdev      | {t.stdev_s * 1000:.3f} ms |",
            ]
        if result.benchmark:
            lines += ["",
                      f"**Throughput:** "
                      f"{result.benchmark.ops_per_second:.2f} ops/s"]
        if result.cpu_hotspots:
            lines += ["", "## CPU hotspots", "",
                      "| Function | Location | ncalls | tottime | cumtime |",
                      "|---|---|---|---|---|"]
            for h in result.cpu_hotspots:
                loc = f"{h.file}:{h.line}" if h.file else "-"
                lines.append(
                    f"| `{h.function}` | {loc} | {h.ncalls} | "
                    f"{h.tottime_s * 1000:.2f} ms | {h.cumtime_s * 1000:.2f} ms |"
                )
        if result.memory:
            m = result.memory
            lines += ["", "## Memory", "",
                      f"- Peak RSS:         **{_mb(m.peak_rss_bytes)}**",
                      f"- Peak tracemalloc: **{_mb(m.peak_tracemalloc_bytes)}**",
                      f"- Held at end:      {_mb(m.current_tracemalloc_bytes)}",
                      f"- Samples:          {len(m.samples)}"]
            if m.top_allocations:
                lines += ["", "### Top allocations", "",
                          "| Location | Size | Count |", "|---|---|---|"]
                for a in m.top_allocations:
                    lines.append(f"| {a.file}:{a.line} | "
                                 f"{_mb(a.size_bytes)} | {a.count} |")
        if result.process:
            p = result.process
            lines += ["", "## Process",
                      f"- Exit code: {p.exit_code}",
                      f"- Stdout ({len(p.stdout)} chars): "
                      f"{(p.stdout[:200] + '…') if len(p.stdout) > 200 else p.stdout}",
                      f"- Stderr ({len(p.stderr)} chars): "
                      f"{(p.stderr[:200] + '…') if len(p.stderr) > 200 else p.stderr}"]

        if recs:
            lines += ["", "## Recommendations", ""]
            for r in recs:
                lines.append(f"### [{r.priority.value.upper()}] {r.title} "
                             f"_({r.source})_")
                lines += ["", r.detail]
                if r.evidence:
                    lines += ["", f"_Evidence:_ {r.evidence}"]
                if r.suggested_actions:
                    lines.append("")
                    for a in r.suggested_actions:
                        lines.append(f"- {a}")
                lines.append("")

        return "\n".join(lines).rstrip() + "\n"
