"""Filesystem walker: yields file paths respecting IgnoreMatcher."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from engines.scanner.ignore import IgnoreMatcher


def walk_files(
    root: Path,
    matcher: IgnoreMatcher,
    *,
    max_depth: int | None = None,
    follow_symlinks: bool = False,
) -> Iterator[Path]:
    root = root.resolve()

    def _walk(current: Path, depth: int) -> Iterator[Path]:
        if max_depth is not None and depth > max_depth:
            return
        try:
            entries = list(current.iterdir())
        except (PermissionError, OSError):
            return
        for entry in entries:
            if entry.is_symlink() and not follow_symlinks:
                continue
            if matcher.is_ignored(entry):
                continue
            if entry.is_dir():
                yield from _walk(entry, depth + 1)
            elif entry.is_file():
                yield entry

    yield from _walk(root, 0)
