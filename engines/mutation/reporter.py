"""Markdown / JSON reporters for mutation runs."""
from __future__ import annotations

import json
from collections import Counter

from engines.mutation.models import (
    MutantStatus,
    MutationResult,
    MutationScore,
)


class Reporter:
    def markdown(
        self,
        results: list[MutationResult],
        score: MutationScore,
        suggestions: list[str],
    ) -> str:
        pct = score.score * 100
        lines = [
            "# Mutation Testing Report",
            "",
            f"- Score: **{pct:.2f}%**",
            f"- Total mutants: {score.total}",
            f"- Killed: {score.killed} · Survived: {score.survived} · "
            f"Timeout: {score.timeout} · Errors: {score.errors} · "
            f"Skipped: {score.skipped}",
            "",
            "## Breakdown by operator",
            "",
            "| Operator | Total | Killed | Survived |",
            "|---|---:|---:|---:|",
        ]
        by_op: dict[str, list[int]] = {}
        for r in results:
            row = by_op.setdefault(r.mutant.operator.value, [0, 0, 0])
            row[0] += 1
            if r.status is MutantStatus.KILLED or r.status is MutantStatus.TIMEOUT:
                row[1] += 1
            elif r.status is MutantStatus.SURVIVED:
                row[2] += 1
        for op, (t, k, s) in sorted(by_op.items()):
            lines.append(f"| {op} | {t} | {k} | {s} |")

        survivors = [r for r in results if r.status is MutantStatus.SURVIVED]
        if survivors:
            lines += ["", "## Surviving mutants", ""]
            for r in survivors[:100]:
                m = r.mutant
                lines.append(
                    f"- `{m.file}:{m.line}` — **{m.operator.value}** "
                    f"({m.description})\n"
                    f"  - original: `{m.original}`\n"
                    f"  - mutated:  `{m.mutated}`"
                )
            if len(survivors) > 100:
                lines.append(f"...and {len(survivors) - 100} more.")

        errors = [r for r in results if r.status is MutantStatus.ERROR]
        if errors:
            lines += ["", "## Errored mutants", ""]
            for r in errors[:20]:
                lines.append(f"- `{r.mutant.file}:{r.mutant.line}` — "
                             f"{r.message or 'unknown error'}")

        if suggestions:
            lines += ["", "## Suggested improvements", ""]
            for s in suggestions:
                lines.append(f"- {s}")

        return "\n".join(lines) + "\n"

    def json(self, results: list[MutationResult], score: MutationScore,
             suggestions: list[str]) -> str:
        payload = {
            "score": {
                "value": score.score,
                "totals": score.model_dump(),
            },
            "operator_summary": dict(
                Counter(r.mutant.operator.value for r in results)
            ),
            "results": [r.model_dump(mode="json") for r in results],
            "suggestions": suggestions,
        }
        return json.dumps(payload, indent=2, default=str)
