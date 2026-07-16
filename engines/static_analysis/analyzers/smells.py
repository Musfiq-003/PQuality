"""Common code smells: deep nesting, magic numbers, duplicated string literals,
too-many-locals, bare `except`."""
from __future__ import annotations

import ast
from collections import Counter

from engines.static_analysis.models import AnalysisRequest, Finding, Severity

_NEST_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While,
               ast.With, ast.AsyncWith, ast.Try)

_ALLOWED_NUMBERS = {-1, 0, 1, 2, 10, 100, 1000}


class CodeSmellAnalyzer:
    def analyze(
        self, path: str, tree: ast.Module, request: AnalysisRequest,
    ) -> list[Finding]:
        findings: list[Finding] = []
        findings.extend(self._nesting(path, tree, request.max_nesting))
        findings.extend(self._magic_numbers(path, tree))
        findings.extend(self._duplicated_strings(path, tree))
        findings.extend(self._bare_except(path, tree))
        findings.extend(self._too_many_locals(path, tree))
        return findings

    # ---------------------------------------------------------------- nesting
    def _nesting(self, path: str, tree: ast.Module, limit: int) -> list[Finding]:
        out: list[Finding] = []

        def walk(node: ast.AST, depth: int, func: str | None) -> None:
            for child in ast.iter_child_nodes(node):
                new_func = func
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    new_func = child.name
                    walk(child, 0, new_func)
                    continue
                if isinstance(child, _NEST_NODES):
                    if depth + 1 > limit:
                        out.append(Finding(
                            rule="smell.deep_nesting",
                            category="smell",
                            severity=Severity.MEDIUM,
                            message=(f"nesting depth {depth + 1} exceeds "
                                     f"limit {limit}"
                                     + (f" in `{new_func}`" if new_func else "")),
                            file=path, line=getattr(child, "lineno", 0),
                            symbol=new_func,
                            metadata={"depth": depth + 1},
                        ))
                    walk(child, depth + 1, new_func)
                else:
                    walk(child, depth, new_func)

        walk(tree, 0, None)
        return out

    # ---------------------------------------------------------- magic numbers
    def _magic_numbers(self, path: str, tree: ast.Module) -> list[Finding]:
        out: list[Finding] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant):
                continue
            v = node.value
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)) and v not in _ALLOWED_NUMBERS:
                out.append(Finding(
                    rule="smell.magic_number",
                    category="smell",
                    severity=Severity.INFO,
                    message=f"magic number `{v}` — extract to a named constant",
                    file=path, line=getattr(node, "lineno", 0),
                    metadata={"value": v},
                ))
        return out

    # -------------------------------------------------------- duplicate strings
    def _duplicated_strings(self, path: str, tree: ast.Module) -> list[Finding]:
        counts: Counter[str] = Counter()
        first_line: dict[str, int] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if len(node.value) < 4:
                    continue
                counts[node.value] += 1
                first_line.setdefault(node.value, getattr(node, "lineno", 0))
        out: list[Finding] = []
        for text, n in counts.items():
            if n >= 4:
                out.append(Finding(
                    rule="smell.duplicated_string",
                    category="smell",
                    severity=Severity.LOW,
                    message=(f"string literal repeated {n} times "
                             f"— consider a constant"),
                    file=path, line=first_line[text],
                    metadata={"occurrences": n, "sample": text[:60]},
                ))
        return out

    # --------------------------------------------------------------- bare except
    def _bare_except(self, path: str, tree: ast.Module) -> list[Finding]:
        out: list[Finding] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                out.append(Finding(
                    rule="smell.bare_except",
                    category="smell",
                    severity=Severity.MEDIUM,
                    message="bare `except:` swallows all errors including "
                            "KeyboardInterrupt",
                    file=path, line=node.lineno,
                ))
        return out

    # --------------------------------------------------------- too many locals
    def _too_many_locals(self, path: str, tree: ast.Module,
                         limit: int = 15) -> list[Finding]:
        out: list[Finding] = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            names: set[str] = set()
            for sub in ast.walk(node):
                if isinstance(sub, ast.Assign):
                    for t in sub.targets:
                        if isinstance(t, ast.Name):
                            names.add(t.id)
                elif isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Name):
                    names.add(sub.target.id)
            if len(names) > limit:
                out.append(Finding(
                    rule="smell.too_many_locals",
                    category="smell",
                    severity=Severity.LOW,
                    message=(f"function `{node.name}` defines {len(names)} "
                             f"local variables (limit {limit})"),
                    file=path, line=node.lineno, symbol=node.name,
                    metadata={"locals": len(names)},
                ))
        return out
