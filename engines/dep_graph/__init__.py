"""Dependency Graph engine.

Builds import/module and package-level dependency graphs from AST parser
output, detects circular dependencies, and persists results via a
pluggable `GraphStore`.
"""
from __future__ import annotations

from engines.dep_graph.cycles import find_cycles
from engines.dep_graph.engine import DependencyGraphEngine
from engines.dep_graph.models import (
    Cycle,
    DependencyGraph,
    GraphEdge,
    GraphMetrics,
    GraphNode,
    PackageDependency,
)
from engines.dep_graph.store import GraphStore, InMemoryGraphStore, JSONFileGraphStore

__all__ = [
    "Cycle",
    "DependencyGraph",
    "DependencyGraphEngine",
    "GraphEdge",
    "GraphMetrics",
    "GraphNode",
    "GraphStore",
    "InMemoryGraphStore",
    "JSONFileGraphStore",
    "PackageDependency",
    "find_cycles",
]
