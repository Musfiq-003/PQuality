"""Render `ScanResult` as Markdown, JSON, or SARIF."""
from __future__ import annotations

import json
from datetime import datetime

from agents.security.models import (
    Finding,
    ReportFormat,
    ScanResult,
    SecurityReport,
    Severity,
)


_SEV_EMOJI = {
    Severity.CRITICAL: "🛑", Severity.HIGH: "🔴", Severity.MEDIUM: "🟠",
    Severity.LOW: "🟡", Severity.INFO: "ℹ️",
}


class SecurityReporter:
    def render(
        self,
        result: ScanResult,
        *,
        format: ReportFormat = ReportFormat.MARKDOWN,
        run_id: str | None = None,
    ) -> SecurityReport:
        if format is ReportFormat.JSON:
            content = json.dumps(
                {"run_id": run_id, **result.model_dump(mode="json")},
                indent=2, default=str,
            )
        elif format is ReportFormat.SARIF:
            content = json.dumps(self._sarif(result), indent=2)
        else:
            content = self._markdown(result, run_id)
        return SecurityReport(format=format, content=content,
                              generated_at=datetime.utcnow())

    # ----- Markdown -----
    def _markdown(self, result: ScanResult, run_id: str | None) -> str:
        s = result.summary
        head = [
            f"# Security Report{f' — {run_id}' if run_id else ''}",
            "",
            f"- Duration: {result.duration_s:.2f}s",
            f"- Total findings: **{s.total}**",
            f"- Highest severity: "
            f"**{s.highest_severity.value if s.highest_severity else 'none'}**",
            f"- Status: {'❌ FAILED' if s.failed else '✅ PASS'}",
            "",
            "## Scanners",
            "",
            "| Scanner | Ran | OK | Findings | Duration | Notes |",
            "|---|---|---|---|---|---|",
        ]
        for r in result.runs:
            head.append(
                f"| `{r.scanner.value}` | {'✔' if r.executed else '—'} | "
                f"{'✔' if r.ok else '✖'} | {r.findings_count} | "
                f"{r.duration_s:.2f}s | {(r.error or '').splitlines()[0][:80]} |"
            )
        head.append("")

        head += ["## Summary by severity", "",
                 "| Severity | Count |", "|---|---|"]
        for sev in (Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM,
                    Severity.LOW, Severity.INFO):
            head.append(f"| {sev.value} | {s.by_severity.get(sev, 0)} |")
        head.append("")

        if result.findings:
            head += ["## Findings", ""]
            for f in result.findings:
                head.append(
                    f"### {_SEV_EMOJI.get(f.severity, '')} "
                    f"[{f.severity.value.upper()}] {f.title}"
                )
                head.append("")
                loc = f"`{f.path}`" + (f":{f.line}" if f.line else "") \
                    if f.path else "-"
                head.append(f"- Scanner: `{f.scanner.value}`  "
                            f"Rule: `{f.rule_id or '-'}`")
                head.append(f"- Location: {loc}")
                if f.package:
                    head.append(f"- Package: `{f.package}` "
                                f"({f.installed_version or '?'})")
                if f.fixed_versions:
                    head.append(f"- Fixed in: {', '.join(f.fixed_versions)}")
                if f.cwe:
                    head.append("- CWE: " + ", ".join(f.cwe))
                head.append("")
                head.append(f.message or "-")
                if f.snippet:
                    head += ["", "```", f.snippet.strip(), "```"]
                if f.explanation:
                    head += ["", "**AI explanation**", "", f.explanation]
                head.append("")
        return "\n".join(head).rstrip() + "\n"

    # ----- SARIF (2.1.0, minimal) -----
    def _sarif(self, result: ScanResult) -> dict:
        runs_by_scanner: dict[str, list[Finding]] = {}
        for f in result.findings:
            runs_by_scanner.setdefault(f.scanner.value, []).append(f)
        return {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [{
                "tool": {"driver": {"name": scanner}},
                "results": [_sarif_result(f) for f in items],
            } for scanner, items in runs_by_scanner.items()],
        }


def _sarif_level(sev: Severity) -> str:
    return {
        Severity.CRITICAL: "error", Severity.HIGH: "error",
        Severity.MEDIUM: "warning", Severity.LOW: "note",
        Severity.INFO: "note",
    }[sev]


def _sarif_result(f: Finding) -> dict:
    loc = {}
    if f.path:
        loc = {"physicalLocation": {
            "artifactLocation": {"uri": f.path},
            "region": {"startLine": f.line or 1,
                       **({"endLine": f.end_line} if f.end_line else {})},
        }}
    return {
        "ruleId": f.rule_id or f.title,
        "level": _sarif_level(f.severity),
        "message": {"text": f.message or f.title},
        "locations": [loc] if loc else [],
    }
