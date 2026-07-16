"""Call- and dependency-graph builders from parsed modules."""
from __future__ import annotations

from engines.ast_parser.models import CallEdge, DependencyEdge, Graph, ModuleInfo


def build_call_graph(modules: list[ModuleInfo]) -> Graph:
    nodes: set[str] = set()
    edges: list[CallEdge] = []

    for mod in modules:
        for fn in mod.functions:
            nodes.add(fn.qualified_name)
            for callee in fn.calls:
                nodes.add(callee)
                edges.append(
                    CallEdge(
                        caller=fn.qualified_name,
                        callee=callee,
                        file=mod.path,
                        line=fn.location.start_line,
                    )
                )
        for cls in mod.classes:
            nodes.add(cls.qualified_name)
            for method in cls.methods:
                nodes.add(method.qualified_name)
                for callee in method.calls:
                    nodes.add(callee)
                    edges.append(
                        CallEdge(
                            caller=method.qualified_name,
                            callee=callee,
                            file=mod.path,
                            line=method.location.start_line,
                        )
                    )
    return Graph(
        nodes=sorted(nodes),
        edges=[e.model_dump(mode="json") for e in edges],
    )


def build_dependency_graph(modules: list[ModuleInfo]) -> Graph:
    nodes: set[str] = {m.module for m in modules if m.module}
    edges: list[DependencyEdge] = []
    for mod in modules:
        for imp in mod.imports:
            target = imp.module or ""
            if imp.name and target:
                target_full = target
            else:
                target_full = target or (imp.name or "")
            if not target_full:
                continue
            nodes.add(target_full)
            edges.append(
                DependencyEdge(
                    source_module=mod.module,
                    target_module=target_full,
                    kind="from_import" if imp.name else "import",
                    file=mod.path,
                    line=imp.location.start_line,
                )
            )
    return Graph(
        nodes=sorted(nodes),
        edges=[e.model_dump(mode="json") for e in edges],
    )
