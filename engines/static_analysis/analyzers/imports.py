"""Unused-import detection (module-level)."""
from __future__ import annotations

import ast

from engines.static_analysis.models import Finding, Severity


class UnusedImportsAnalyzer:
    def analyze(self, path: str, tree: ast.Module) -> list[Finding]:
        imports: dict[str, tuple[int, str]] = {}  # local_name -> (line, source)
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    name = alias.asname or alias.name.split(".")[0]
                    imports[name] = (node.lineno, alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    name = alias.asname or alias.name
                    imports[name] = (node.lineno,
                                     f"{mod}.{alias.name}" if mod else alias.name)

        # Names referenced anywhere below top-level imports.
        used: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                used.add(node.id)
            elif isinstance(node, ast.Attribute):
                base = node
                while isinstance(base, ast.Attribute):
                    base = base.value
                if isinstance(base, ast.Name):
                    used.add(base.id)

        # Also honor `__all__` exports as usage.
        for node in tree.body:
            if (isinstance(node, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "__all__"
                            for t in node.targets)
                    and isinstance(node.value, (ast.List, ast.Tuple))):
                for elt in node.value.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        used.add(elt.value)

        findings: list[Finding] = []
        for name, (line, source) in imports.items():
            if name in used:
                continue
            findings.append(Finding(
                rule="imports.unused",
                category="imports",
                severity=Severity.LOW,
                message=f"unused import `{source}` (bound as `{name}`)",
                file=path, line=line, symbol=name,
                metadata={"source": source},
            ))
        return findings
