"""AST Parser engine.

Extracts modules, classes, functions, methods, decorators, inheritance
and imports; builds call and dependency graphs. Pluggable per language.
"""
from __future__ import annotations

from engines.ast_parser.graph import build_call_graph, build_dependency_graph
from engines.ast_parser.models import (
    CallEdge,
    ClassInfo,
    Decorator,
    DependencyEdge,
    FunctionInfo,
    Graph,
    ImportSymbol,
    ModuleInfo,
    Parameter,
    ParseResult,
    SourceLocation,
)
from engines.ast_parser.parser import ASTParser
from engines.ast_parser.plugin import LanguageParser, LanguageParserRegistry

__all__ = [
    "ASTParser",
    "CallEdge",
    "ClassInfo",
    "Decorator",
    "DependencyEdge",
    "FunctionInfo",
    "Graph",
    "ImportSymbol",
    "LanguageParser",
    "LanguageParserRegistry",
    "ModuleInfo",
    "Parameter",
    "ParseResult",
    "SourceLocation",
    "build_call_graph",
    "build_dependency_graph",
]
