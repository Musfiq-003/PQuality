"""DependencyGraphEngine: builds import/package graphs, detects cycles, stores."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from engines.ast_parser import ASTParser, ImportSymbol, ModuleInfo
from engines.dep_graph.cycles import find_cycles
from engines.dep_graph.models import (
    Cycle,
    DependencyGraph,
    GraphEdge,
    GraphMetrics,
    GraphNode,
    PackageDependency,
)
from engines.dep_graph.store import GraphStore


class DependencyGraphEngine:
    """Analyze imports, relationships, packages, and circular dependencies."""

    def __init__(
        self,
        *,
        ast_parser: ASTParser | None = None,
        store: GraphStore | None = None,
        package_depth: int = 1,
    ) -> None:
        self._ast = ast_parser or ASTParser()
        self._store = store
        self._package_depth = max(1, package_depth)

    # -- Public entrypoints -------------------------------------------------

    def build_from_modules(
        self,
        modules: list[ModuleInfo],
        *,
        root: str | Path,
    ) -> DependencyGraph:
        root_str = str(Path(root).resolve())
        internal = {m.module for m in modules if m.module}
        nodes: dict[str, GraphNode] = {}
        edges: list[GraphEdge] = []

        for mod in modules:
            nodes[mod.module] = GraphNode(
                id=mod.module,
                kind="module",
                file=mod.path,
                package=self._package_of(mod.module),
                is_external=False,
            )
            for imp in mod.imports:
                target = self._resolve_import(mod.module, imp, internal)
                if not target:
                    continue
                is_external = target not in internal
                if target not in nodes:
                    nodes[target] = GraphNode(
                        id=target,
                        kind="external" if is_external else "module",
                        package=self._package_of(target),
                        is_external=is_external,
                    )
                edges.append(
                    GraphEdge(
                        source=mod.module,
                        target=target,
                        kind="from_import" if imp.name else "import",
                        file=mod.path,
                        line=imp.location.start_line,
                    )
                )

        cycle_nodes = find_cycles(
            list(nodes.keys()),
            [(e.source, e.target) for e in edges if not nodes[e.target].is_external],
        )
        cycles = [Cycle(nodes=c, length=len(c), scope="module") for c in cycle_nodes]

        package_deps, package_cycles = self._package_rollup(nodes, edges)
        metrics = self._metrics(nodes, edges, cycles)

        return DependencyGraph(
            root=root_str,
            generated_at=datetime.now(tz=timezone.utc),
            nodes=list(nodes.values()),
            edges=edges,
            cycles=cycles,
            package_dependencies=package_deps,
            package_cycles=package_cycles,
            metrics=metrics,
        )

    def build_from_directory(self, root: str | Path) -> DependencyGraph:
        parse = self._ast.parse_directory(root)
        return self.build_from_modules(parse.modules, root=root)

    def save(self, graph: DependencyGraph, *, key: str) -> str:
        if self._store is None:
            raise RuntimeError("No GraphStore configured on this engine.")
        return self._store.save(graph, key=key)

    def load(self, key: str) -> DependencyGraph | None:
        if self._store is None:
            raise RuntimeError("No GraphStore configured on this engine.")
        return self._store.load(key)

    # -- Internals ----------------------------------------------------------

    def _package_of(self, module: str) -> str:
        parts = module.split(".")
        return ".".join(parts[: self._package_depth]) or module

    def _resolve_import(
        self, current_module: str, imp: ImportSymbol, internal: set[str]
    ) -> str | None:
        if imp.is_relative:
            base_parts = current_module.split(".")
            up = max(1, imp.level)
            base = base_parts[:-up] if len(base_parts) >= up else []
            pieces = [p for p in (imp.module, imp.name) if p]
            target_parts = base + [p for chunk in pieces for p in chunk.split(".") if p]
            return ".".join(target_parts) or None

        target = imp.module or imp.name or ""
        if not target:
            return None
        if imp.name and imp.module:
            candidate = f"{imp.module}.{imp.name}"
            if candidate in internal:
                return candidate
        return target

    def _package_rollup(
        self,
        nodes: dict[str, GraphNode],
        edges: list[GraphEdge],
    ) -> tuple[list[PackageDependency], list[Cycle]]:
        pair_counts: Counter[tuple[str, str, bool]] = Counter()
        for edge in edges:
            src_pkg = nodes[edge.source].package or edge.source
            tgt_pkg = nodes[edge.target].package or edge.target
            if src_pkg == tgt_pkg:
                continue
            is_external = nodes[edge.target].is_external
            pair_counts[(src_pkg, tgt_pkg, is_external)] += 1

        deps = [
            PackageDependency(source=s, target=t, weight=w, is_external=ext)
            for (s, t, ext), w in pair_counts.items()
        ]

        internal_edges = [(d.source, d.target) for d in deps if not d.is_external]
        pkg_nodes = {d.source for d in deps} | {d.target for d in deps if not d.is_external}
        pkg_cycles = [
            Cycle(nodes=c, length=len(c), scope="package")
            for c in find_cycles(list(pkg_nodes), internal_edges)
        ]
        return deps, pkg_cycles

    def _metrics(
        self,
        nodes: dict[str, GraphNode],
        edges: list[GraphEdge],
        cycles: list[Cycle],
    ) -> GraphMetrics:
        fan_in: dict[str, int] = defaultdict(int)
        fan_out: dict[str, int] = defaultdict(int)
        for e in edges:
            fan_out[e.source] += 1
            fan_in[e.target] += 1
        return GraphMetrics(
            node_count=len(nodes),
            edge_count=len(edges),
            external_node_count=sum(1 for n in nodes.values() if n.is_external),
            cycle_count=len(cycles),
            max_in_degree=max(fan_in.values(), default=0),
            max_out_degree=max(fan_out.values(), default=0),
            fan_in=dict(fan_in),
            fan_out=dict(fan_out),
        )

