"""Shared helpers: file discovery, source loading."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Iterator


def iter_python_files(paths: list[str], exclude: list[str]) -> Iterator[Path]:
    exclude_set = set(exclude)
    for raw in paths:
        p = Path(raw)
        if p.is_file() and p.suffix == ".py":
            yield p
            continue
        if not p.is_dir():
            continue
        for f in sorted(p.rglob("*.py")):
            if any(part in exclude_set for part in f.parts):
                continue
            yield f


def parse(path: Path) -> tuple[str, ast.Module] | None:
    try:
        src = path.read_text(encoding="utf-8")
        return src, ast.parse(src, filename=str(path))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return None
