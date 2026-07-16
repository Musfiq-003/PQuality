"""Section builders: turn Coverage/Security/Performance data into ReportSections."""
from __future__ import annotations

from engines.report.models import (
    ChartSpec,
    ChartType,
    CoverageData,
    PerformanceData,
    ReportSection,
    SecurityData,
    Severity,
)


def coverage_section(data: CoverageData) -> ReportSection:
    body_lines = [
        f"**Overall coverage:** {data.percent:.2f}%",
        f"- Lines: {data.lines_covered} / {data.lines_total}",
    ]
    if data.branches_total:
        body_lines.append(f"- Branches: {data.branches_covered} / {data.branches_total}")

    charts: list[ChartSpec] = []
    if data.files:
        worst = sorted(data.files, key=lambda f: f.percent)[:10]
        charts.append(
            ChartSpec(
                id="coverage-worst-files",
                title="Lowest coverage files",
                type=ChartType.BAR,
                labels=[_short(f.path) for f in worst],
                series=[round(f.percent, 1) for f in worst],
                unit="%",
            )
        )
        body_lines.append("")
        body_lines.append("| File | Coverage |")
        body_lines.append("| --- | ---: |")
        for f in worst:
            body_lines.append(f"| `{f.path}` | {f.percent:.1f}% |")

    return ReportSection(
        id="coverage",
        title="Coverage",
        body_markdown="\n".join(body_lines),
        charts=charts,
        metrics={"percent": data.percent, "files": len(data.files)},
    )


def security_section(data: SecurityData) -> ReportSection:
    counts = data.counts()
    total = sum(counts.values())
    body_lines = [f"**Total findings:** {total}"]
    for sev in Severity:
        body_lines.append(f"- {sev.value.title()}: {counts[sev.value]}")

    charts: list[ChartSpec] = []
    if total:
        charts.append(
            ChartSpec(
                id="security-severity",
                title="Findings by severity",
                type=ChartType.PIE,
                labels=[s.value.title() for s in Severity if counts[s.value]],
                series=[counts[s.value] for s in Severity if counts[s.value]],
            )
        )

    if data.findings:
        body_lines.append("")
        body_lines.append("### Top findings")
        body_lines.append("| Severity | ID | Title | Location |")
        body_lines.append("| --- | --- | --- | --- |")
        top = sorted(data.findings, key=lambda f: _sev_rank(f.severity))[:10]
        for f in top:
            loc = f"`{f.file}:{f.line}`" if f.file and f.line else (f.file or "—")
            body_lines.append(
                f"| **{f.severity.value.upper()}** | `{f.id}` | {f.title} | {loc} |"
            )

    return ReportSection(
        id="security",
        title="Security",
        body_markdown="\n".join(body_lines),
        charts=charts,
        metrics={"total": total, **counts},
    )


def performance_section(data: PerformanceData) -> ReportSection:
    if not data.samples:
        return ReportSection(id="performance", title="Performance", body_markdown="_No samples._")

    body_lines = []
    if data.slo_p95_ms:
        body_lines.append(f"**SLO (p95):** {data.slo_p95_ms:.0f} ms")
    body_lines.append("| Endpoint | p50 (ms) | p95 (ms) | p99 (ms) | RPS |")
    body_lines.append("| --- | ---: | ---: | ---: | ---: |")
    for s in data.samples:
        rps = f"{s.throughput_rps:.0f}" if s.throughput_rps is not None else "—"
        body_lines.append(f"| `{s.label}` | {s.p50_ms:.0f} | {s.p95_ms:.0f} | {s.p99_ms:.0f} | {rps} |")

    charts = [
        ChartSpec(
            id="performance-p95",
            title="p95 latency by endpoint",
            type=ChartType.BAR,
            labels=[s.label for s in data.samples],
            series=[round(s.p95_ms, 1) for s in data.samples],
            unit="ms",
        )
    ]
    if len(data.samples) >= 3:
        charts.append(
            ChartSpec(
                id="performance-p50-line",
                title="p50 across endpoints",
                type=ChartType.LINE,
                labels=[s.label for s in data.samples],
                series=[round(s.p50_ms, 1) for s in data.samples],
                unit="ms",
            )
        )

    return ReportSection(
        id="performance",
        title="Performance",
        body_markdown="\n".join(body_lines),
        charts=charts,
        metrics={"samples": len(data.samples)},
    )


def _short(path: str, n: int = 28) -> str:
    return path if len(path) <= n else "…" + path[-(n - 1) :]


_SEV_ORDER = [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO]


def _sev_rank(s: Severity) -> int:
    return _SEV_ORDER.index(s)
