"""Directory tree builder (bounded depth)."""
from __future__ import annotations

from pathlib import Path

from engines.scanner.ignore import IgnoreMatcher
from engines.scanner.models import DirectoryNode
from engines.scanner.plugin import ScanContext, ScannerPlugin


class DirectoryTreeDetector(ScannerPlugin):
    name = "tree"
    order = 50

    def run(self, ctx: ScanContext) -> None:
        max_depth = int(ctx.options.get("tree_max_depth", 6))
        ctx.result.tree = _build(ctx.root, ctx.root, ctx.matcher, 0, max_depth)


def _build(
    root: Path, current: Path, matcher: IgnoreMatcher, depth: int, max_depth: int
) -> DirectoryNode:
    rel = current.relative_to(root).as_posix() or "."
    node = DirectoryNode(
        name=current.name or root.name,
        path=rel,
        kind="dir" if current.is_dir() else "file",
    )
    if current.is_file():
        try:
            node.size_bytes = current.stat().st_size
        except OSError:
            node.size_bytes = 0
        return node
    if depth >= max_depth:
        return node
    try:
        entries = sorted(current.iterdir(), key=lambda p: (p.is_file(), p.name))
    except (PermissionError, OSError):
        return node
    for entry in entries:
        if matcher.is_ignored(entry):
            continue
        if entry.is_symlink():
            continue
        node.children.append(_build(root, entry, matcher, depth + 1, max_depth))
    node.size_bytes = sum(c.size_bytes for c in node.children)
    return node
