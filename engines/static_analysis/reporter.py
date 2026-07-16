"""Markdown / JSON reporter for static-analysis runs."""
from __future__ import annotations

import json
from collections import Counter

from engines.static_analysis.models import AnalysisReport, Severity

_SEVERITY_ORDER = {Severity.HIGH: 0, Severity.MEDIUM: 1,
                   Severity.LOW: 2, Severity.INFO: 3}


class Reporter:
    def render(self, report: AnalysisReport, *, format: str = "markdown") -> str:
        return self._json(report) if format == "json" else self._markdown(report)

    # ---------------------------------------------------------------- markdown
    def _markdown(self, r: AnalysisReport) -> str:
        by_sev = Counter(f.severity.value for f in r.findings)
        by_cat = Counter(f.category for f in r.findings)
        lines = [
            "# Static Analysis Report",
            "",
            f"- Files analyzed: **{r.files_analyzed}**",
            f"- Findings: **{len(r.findings)}** "
            f"(high: {by_sev.get('high', 0)}, "
            f"medium: {by_sev.get('medium', 0)}, "
            f"low: {by_sev.get('low', 0)}, "
            f"info: {by_sev.get('info', 0)})",
            "",
            "## Findings by category",
            "",
            "| Category | Count |",
            "|---|---:|",
        ]
        for cat, n in sorted(by_cat.items(), key=lambda kv: -kv[1]):
            lines.append(f"| {cat} | {n} |")

        # Top complexity offenders.
        all_complexity = [c for f in r.files for c in f.complexity]
        if all_complexity:
            top = sorted(all_complexity, key=lambda c: -c.cyclomatic)[:15]
            lines += ["", "## Most complex functions", "",
                      "| File | Function | Cyclomatic | Cognitive | Lines | Params |",
                      "|---|---|---:|---:|---:|---:|"]
            for c in top:
                lines.append(f"| `{c.file}:{c.line}` | `{c.function}` "
                             f"| {c.cyclomatic} | {c.cognitive} "
                             f"| {c.length} | {c.parameters} |")

        # Maintainability offenders.
        mi = [f.maintainability for f in r.files if f.maintainability]
        if mi:
            worst = sorted(mi, key=lambda m: m.index)[:10]
            lines += ["", "## Lowest maintainability", "",
                      "| File | Index | SLOC | Avg CC |",
                      "|---|---:|---:|---:|"]
            for m in worst:
                lines.append(f"| `{m.file}` | {m.index:.1f} "
                             f"| {m.sloc} | {m.avg_complexity:.1f} |")

        # Findings listing.
        ordered = sorted(r.findings,
                         key=lambda f: (_SEVERITY_ORDER[f.severity], f.file, f.line))
        if ordered:
            lines += ["", "## Findings", ""]
            for f in ordered[:200]:
                loc = f"{f.file}:{f.line}" if f.line else f.file
                lines.append(f"- **[{f.severity.value}]** `{f.rule}` "
                             f"— {f.message} (`{loc}`)")
            if len(ordered) > 200:
                lines.append(f"\n_…and {len(ordered) - 200} more._")
        return "\n".join(lines) + "\n"

    # ------------------------------------------------------------------- json
    def _json(self, r: AnalysisReport) -> str:
        return json.dumps(r.model_dump(mode="json"), indent=2, default=str)
