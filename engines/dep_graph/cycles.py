"""Strongly-connected-component cycle detection (iterative Tarjan)."""
from __future__ import annotations

from collections import defaultdict


def find_cycles(nodes: list[str], edges: list[tuple[str, str]]) -> list[list[str]]:
    """Return every SCC of size > 1 (or self-loops) as a sorted list.

    Iterative Tarjan to survive deep graphs without recursion limits.
    """
    graph: dict[str, list[str]] = defaultdict(list)
    node_set = set(nodes)
    for src, dst in edges:
        node_set.add(src)
        node_set.add(dst)
        graph[src].append(dst)

    index_of: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    index = 0
    sccs: list[list[str]] = []

    for start in node_set:
        if start in index_of:
            continue
        # (node, iterator over successors, is_first_visit)
        work: list[tuple[str, list[str], int]] = [(start, list(graph.get(start, ())), 0)]
        call_stack: list[str] = []

        while work:
            node, succs, i = work[-1]
            if i == 0:
                index_of[node] = index
                lowlink[node] = index
                index += 1
                stack.append(node)
                on_stack.add(node)
                call_stack.append(node)

            if i < len(succs):
                work[-1] = (node, succs, i + 1)
                nxt = succs[i]
                if nxt not in index_of:
                    work.append((nxt, list(graph.get(nxt, ())), 0))
                elif nxt in on_stack:
                    lowlink[node] = min(lowlink[node], index_of[nxt])
                continue

            # post-order
            work.pop()
            call_stack.pop()
            if call_stack:
                parent = call_stack[-1]
                lowlink[parent] = min(lowlink[parent], lowlink[node])

            if lowlink[node] == index_of[node]:
                component: list[str] = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    component.append(w)
                    if w == node:
                        break
                if len(component) > 1 or (
                    len(component) == 1 and component[0] in graph.get(component[0], ())
                ):
                    sccs.append(sorted(component))

    return sccs
