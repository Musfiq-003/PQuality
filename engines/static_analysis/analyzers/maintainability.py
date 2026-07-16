"""Maintainability index (Halstead-inspired approximation).

Formula (bounded 0..100):

    MI = max(0, (171 - 5.2*ln(V) - 0.23*C - 16.2*ln(SLOC)) * 100 / 171)

where V = Halstead volume, C = avg cyclomatic complexity, SLOC = source
lines of code (non-blank, non-comment).
"""
from __future__ import annotations

import ast
import math
import tokenize
from io import BytesIO
from statistics import mean

from engines.static_analysis.analyzers.complexity import _cyclomatic
from engines.static_analysis.models import (
    Finding,
    MaintainabilityMetric,
    Severity,
)

_OP_NODES = (
    ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Assign,
    ast.AugAssign, ast.Return, ast.If, ast.For, ast.While, ast.Call,
)


def _halstead_volume(tree: ast.Module) -> float:
    operators: set[str] = set()
    operands: set[str] = set()
    n1 = n2 = 0
    for node in ast.walk(tree):
        if isinstance(node, _OP_NODES):
            operators.add(type(node).__name__)
            n1 += 1
        elif isinstance(node, ast.Name):
            operands.add(node.id)
            n2 += 1
        elif isinstance(node, ast.Constant):
            operands.add(repr(node.value))
            n2 += 1
    N = n1 + n2
    vocab = len(operators) + len(operands)
    if N == 0 or vocab == 0:
        return 1.0
    return N * math.log2(vocab)


def _sloc_counts(source: str) -> tuple[int, int, int]:
    """Return (loc, sloc, comment_lines)."""
    loc = len(source.splitlines())
    sloc = 0
    comments = 0
    try:
        tokens = list(tokenize.tokenize(BytesIO(source.encode("utf-8")).readline))
    except tokenize.TokenizeError:
        return loc, loc, 0
    logical_lines: set[int] = set()
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            comments += 1
        elif tok.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.ENCODING,
                              tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER):
            logical_lines.add(tok.start[0])
    sloc = len(logical_lines)
    return loc, sloc, comments


class MaintainabilityAnalyzer:
    LOW_THRESHOLD = 65.0

    def analyze(
        self, path: str, source: str, tree: ast.Module,
    ) -> tuple[MaintainabilityMetric, list[Finding]]:
        loc, sloc, comments = _sloc_counts(source)
        volume = _halstead_volume(tree)
        cyclomatic_values = [
            _cyclomatic(n) for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        avg_cc = mean(cyclomatic_values) if cyclomatic_values else 1.0

        raw = (171
               - 5.2 * math.log(max(volume, 1.0))
               - 0.23 * avg_cc
               - 16.2 * math.log(max(sloc, 1)))
        index = max(0.0, min(100.0, raw * 100 / 171))

        metric = MaintainabilityMetric(
            file=path, loc=loc, sloc=sloc, comment_lines=comments,
            avg_complexity=avg_cc, index=index,
        )
        findings: list[Finding] = []
        if index < self.LOW_THRESHOLD:
            findings.append(Finding(
                rule="maintainability.low",
                category="maintainability",
                severity=(Severity.HIGH if index < 40 else Severity.MEDIUM),
                message=(f"maintainability index {index:.1f} "
                         f"(below {self.LOW_THRESHOLD:.0f})"),
                file=path, line=1,
                metadata={"index": index, "sloc": sloc,
                          "avg_complexity": avg_cc},
            ))
        return metric, findings
