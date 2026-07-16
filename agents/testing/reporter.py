"""Human and machine-readable report rendering."""
from __future__ import annotations

import json
from xml.sax.saxutils import escape, quoteattr

from agents.testing.models import ReportFormat, TestingReport, TestRunResult


class Reporter:
    def render(self, result: TestRunResult, *,
               format: ReportFormat = ReportFormat.MARKDOWN,
               run_id: str | None = None) -> TestingReport:
        if format is ReportFormat.JSON:
            return TestingReport(
                format=format, run_id=run_id,
                content=json.dumps(result.model_dump(mode="json"), indent=2, default=str),
            )
        if format is ReportFormat.JUNIT:
            return TestingReport(
                format=format, run_id=run_id, content=self._junit(result, run_id),
            )
        return TestingReport(
            format=format, run_id=run_id, content=self._markdown(result),
        )

    @staticmethod
    def _junit(r: TestRunResult, run_id: str | None) -> str:
        suite_name = run_id or "pytest"
        lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<testsuites>"]
        lines.append(
            f'  <testsuite name={quoteattr(suite_name)} tests="{r.total}" '
            f'failures="{r.failed}" errors="{r.errors}" '
            f'skipped="{r.skipped}" time="{r.duration_s:.4f}">'
        )
        for c in r.cases:
            cls = c.file or "pytest"
            lines.append(
                f'    <testcase classname={quoteattr(cls)} '
                f'name={quoteattr(c.nodeid)} time="{c.duration_s:.4f}">'
            )
            outcome = c.outcome.value
            if outcome == "failed":
                lines.append(
                    f'      <failure message={quoteattr(c.message or "failure")}>'
                    f'{escape((c.traceback or "").strip())}</failure>'
                )
            elif outcome == "error":
                lines.append(
                    f'      <error message={quoteattr(c.message or "error")}>'
                    f'{escape((c.traceback or "").strip())}</error>'
                )
            elif outcome in ("skipped", "xfailed", "xpassed"):
                lines.append(
                    f'      <skipped message={quoteattr(c.message or outcome)}/>'
                )
            lines.append("    </testcase>")
        lines += ["  </testsuite>", "</testsuites>", ""]
        return "\n".join(lines)

    @staticmethod
    def _markdown(r: TestRunResult) -> str:
        status = "PASSED" if r.success else "FAILED"
        lines = [
            f"# Test Run Report — {status}",
            "",
            f"- Exit code: `{r.exit_code}`",
            f"- Duration: `{r.duration_s:.2f}s`",
            f"- Command: `{' '.join(r.command)}`",
            "",
            "## Summary",
            "",
            "| Total | Passed | Failed | Errors | Skipped | xfailed | xpassed |",
            "|------:|-------:|-------:|-------:|--------:|--------:|--------:|",
            f"| {r.total} | {r.passed} | {r.failed} | {r.errors} | "
            f"{r.skipped} | {r.xfailed} | {r.xpassed} |",
        ]
        if r.failures:
            lines += ["", "## Failures", ""]
            for f in r.failures:
                lines.append(f"### `{f.nodeid}` — {f.outcome.value}")
                if f.file:
                    loc = f"{f.file}:{f.line}" if f.line else f.file
                    lines.append(f"- Location: `{loc}`")
                if f.message:
                    lines.append(f"- Message: {f.message}")
                if f.traceback:
                    lines += ["", "```text", f.traceback.strip(), "```", ""]
        if r.coverage:
            totals = (r.coverage.get("totals") or {})
            if totals:
                pct = totals.get("percent_covered")
                if pct is not None:
                    lines += ["", f"## Coverage: **{pct:.2f}%**"]
        return "\n".join(lines) + "\n"
