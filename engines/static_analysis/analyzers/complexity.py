"""Cyclomatic + cognitive complexity, function length, parameter count."""
from __future__ import annotations

import ast

from engines.static_analysis.models import (
    AnalysisRequest,
    ComplexityMetric,
    Finding,
    Severity,
)


_DECISION_NODES = (
    ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler,
    ast.With, ast.AsyncWith, ast.Assert, ast.IfExp,
)


def _cyclomatic(func: ast.AST) -> int:
    score = 1
    for node in ast.walk(func):
        if isinstance(node, _DECISION_NODES):
            score += 1
        elif isinstance(node, ast.BoolOp):
            score += max(len(node.values) - 1, 0)
        elif isinstance(node, ast.comprehension):
            score += 1 + len(node.ifs)
    return score


def _cognitive(func: ast.AST) -> int:
    """A lightweight cognitive-complexity approximation: decision nodes
    weighted by nesting depth."""
    total = 0

    def walk(node: ast.AST, depth: int) -> None:
        nonlocal total
        for child in ast.iter_child_nodes(node):
            increment = 0
            if isinstance(child, (ast.If, ast.For, ast.AsyncFor,
                                  ast.While, ast.ExceptHandler)):
                increment = 1 + depth
                total += increment
                walk(child, depth + 1)
            elif isinstance(child, ast.BoolOp):
                total += max(len(child.values) - 1, 0)
                walk(child, depth)
            else:
                walk(child, depth)

    walk(func, 0)
    return total


def _length(func: ast.AST) -> int:
    end = getattr(func, "end_lineno", None) or getattr(func, "lineno", 0)
    start = getattr(func, "lineno", 0)
    return max(end - start + 1, 0)


class ComplexityAnalyzer:
    """Per-function complexity metrics + findings when thresholds are hit."""

    def analyze(
        self, path: str, tree: ast.Module, request: AnalysisRequest,
    ) -> tuple[list[ComplexityMetric], list[Finding]]:
        metrics: list[ComplexityMetric] = []
        findings: list[Finding] = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            cyclo = _cyclomatic(node)
            cog = _cognitive(node)
            length = _length(node)
            params = len(node.args.args) + len(node.args.kwonlyargs)
            metrics.append(ComplexityMetric(
                file=path, function=node.name, line=node.lineno,
                cyclomatic=cyclo, cognitive=cog,
                length=length, parameters=params,
            ))
            if cyclo > request.max_complexity:
                findings.append(Finding(
                    rule="complexity.cyclomatic",
                    category="complexity",
                    severity=(Severity.HIGH if cyclo > request.max_complexity * 2
                              else Severity.MEDIUM),
                    message=(f"function `{node.name}` has cyclomatic "
                             f"complexity {cyclo} (limit {request.max_complexity})"),
                    file=path, line=node.lineno, symbol=node.name,
                    metadata={"cyclomatic": cyclo, "cognitive": cog},
                ))
            if length > request.max_function_length:
                findings.append(Finding(
                    rule="complexity.length",
                    category="complexity",
                    severity=Severity.LOW,
                    message=(f"function `{node.name}` is {length} lines long "
                             f"(limit {request.max_function_length})"),
                    file=path, line=node.lineno, symbol=node.name,
                    metadata={"length": length},
                ))
            if params > request.max_parameters:
                findings.append(Finding(
                    rule="complexity.parameters",
                    category="complexity",
                    severity=Severity.LOW,
                    message=(f"function `{node.name}` takes {params} parameters "
                             f"(limit {request.max_parameters})"),
                    file=path, line=node.lineno, symbol=node.name,
                    metadata={"parameters": params},
                ))
        return metrics, findings
