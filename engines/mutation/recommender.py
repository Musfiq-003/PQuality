"""Human-readable improvement suggestions from mutation results."""
from __future__ import annotations

from collections import Counter

from engines.mutation.models import (
    MutantStatus,
    MutationOperator,
    MutationResult,
    MutationScore,
)

_OPERATOR_TIPS: dict[MutationOperator, str] = {
    MutationOperator.ARITHMETIC:
        "Add tests that assert exact numeric results — a swapped +/− or */÷ "
        "went unnoticed.",
    MutationOperator.COMPARISON:
        "Test boundary conditions (equality, off-by-one) — comparison flips "
        "survived.",
    MutationOperator.BOOLEAN:
        "Cover both branches of and/or expressions and negations.",
    MutationOperator.CONSTANT:
        "Assert on concrete return values, not just truthiness — literal "
        "constants can be swapped without tests noticing.",
    MutationOperator.RETURN:
        "Assert on the return value of the function; a `return None` mutant "
        "survived.",
    MutationOperator.UNARY:
        "Cover sign handling — a `-x → x` mutant survived.",
}


def suggest_improvements(
    results: list[MutationResult], score: MutationScore, *, limit: int = 10,
) -> list[str]:
    tips: list[str] = []

    if score.evaluated == 0:
        return ["No mutants were evaluated — check that the test suite runs "
                "and that source paths contain executable code."]

    pct = score.score * 100
    if pct < 60:
        tips.append(f"Mutation score is low ({pct:.1f}%). Prioritize adding "
                    "assertions to the files listed below.")
    elif pct < 80:
        tips.append(f"Mutation score is {pct:.1f}% — solid, but there are "
                    "still gaps.")
    else:
        tips.append(f"Mutation score is strong ({pct:.1f}%). Focus on the "
                    "remaining survivors.")

    survivors = [r for r in results if r.status is MutantStatus.SURVIVED]
    if survivors:
        by_op = Counter(r.mutant.operator for r in survivors)
        for op, _ in by_op.most_common():
            tips.append(_OPERATOR_TIPS[op])

        by_file = Counter(r.mutant.file for r in survivors)
        for f, n in by_file.most_common(5):
            tips.append(f"`{f}` has {n} surviving mutant(s) — cover it more "
                        "thoroughly.")

    errors = [r for r in results if r.status is MutantStatus.ERROR]
    if errors:
        tips.append(f"{len(errors)} mutant(s) errored — some operators may be "
                    "producing invalid code; consider disabling them for "
                    "problematic files.")

    timeouts = [r for r in results if r.status is MutantStatus.TIMEOUT]
    if timeouts:
        tips.append(f"{len(timeouts)} mutant(s) timed out — likely infinite "
                    "loops; raise the per-mutant timeout or add loop-bound "
                    "assertions.")

    return tips[:limit]
