"""Static Analysis Engine.

Pure-Python AST analysis (no hard third-party dependencies) that reports:

* Cyclomatic complexity per function.
* Dead / unreachable code.
* Unused imports.
* Code smells (long functions, deep nesting, too many parameters,
  magic numbers, duplicated string literals).
* Maintainability index (Halstead-inspired approximation).

Public surface:

* `StaticAnalysisEngine` — orchestrator.
* Analyzers: `ComplexityAnalyzer`, `DeadCodeAnalyzer`,
  `UnusedImportsAnalyzer`, `CodeSmellAnalyzer`, `MaintainabilityAnalyzer`.
* `Reporter` — Markdown / JSON output.
"""
from __future__ import annotations

from engines.static_analysis.analyzers.complexity import ComplexityAnalyzer
from engines.static_analysis.analyzers.dead_code import DeadCodeAnalyzer
from engines.static_analysis.analyzers.imports import UnusedImportsAnalyzer
from engines.static_analysis.analyzers.maintainability import MaintainabilityAnalyzer
from engines.static_analysis.analyzers.smells import CodeSmellAnalyzer
from engines.static_analysis.engine import StaticAnalysisEngine
from engines.static_analysis.models import (
    AnalysisRequest,
    AnalysisReport,
    ComplexityMetric,
    FileReport,
    Finding,
    MaintainabilityMetric,
    Severity,
)
from engines.static_analysis.reporter import Reporter

__all__ = [
    "AnalysisReport",
    "AnalysisRequest",
    "CodeSmellAnalyzer",
    "ComplexityAnalyzer",
    "ComplexityMetric",
    "DeadCodeAnalyzer",
    "FileReport",
    "Finding",
    "MaintainabilityAnalyzer",
    "MaintainabilityMetric",
    "Reporter",
    "Severity",
    "StaticAnalysisEngine",
    "UnusedImportsAnalyzer",
]
