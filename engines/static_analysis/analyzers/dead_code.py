"""Detects unreachable code after `return`/`raise`/`break`/`continue`."""
from __future__ import annotations

import ast

from engines.static_analysis.models import Finding, Severity

_TERMINATORS = (ast.Return, ast.Raise, ast.Break, ast.Continue)


class DeadCodeAnalyzer:
    def analyze(self, path: str, tree: ast.Module) -> list[Finding]:
        findings: list[Finding] = []
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list):
                findings.extend(self._scan_block(path, body))
            orelse = getattr(node, "orelse", None)
            if isinstance(orelse, list):
                findings.extend(self._scan_block(path, orelse))
            finalbody = getattr(node, "finalbody", None)
            if isinstance(finalbody, list):
                findings.extend(self._scan_block(path, finalbody))
        return findings

    @staticmethod
    def _scan_block(path: str, block: list[ast.stmt]) -> list[Finding]:
        out: list[Finding] = []
        for i, stmt in enumerate(block[:-1]):
            if isinstance(stmt, _TERMINATORS):
                nxt = block[i + 1]
                out.append(Finding(
                    rule="dead_code.unreachable",
                    category="dead_code",
                    severity=Severity.MEDIUM,
                    message=(f"unreachable statement after "
                             f"`{type(stmt).__name__.lower()}`"),
                    file=path,
                    line=getattr(nxt, "lineno", getattr(stmt, "lineno", 0)),
                ))
        return out
