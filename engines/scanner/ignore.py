"""Ignore-file handling (.gitignore + built-in defaults) using pathspec."""
from __future__ import annotations

from pathlib import Path

try:
    import pathspec  # type: ignore
except ImportError:  # pragma: no cover
    pathspec = None  # type: ignore

DEFAULT_IGNORES: tuple[str, ...] = (
    ".git/",
    ".hg/",
    ".svn/",
    ".venv/",
    "venv/",
    "env/",
    "node_modules/",
    "dist/",
    "build/",
    "target/",
    ".next/",
    ".nuxt/",
    ".turbo/",
    ".cache/",
    "__pycache__/",
    "*.pyc",
    ".DS_Store",
    ".idea/",
    ".vscode/",
    ".mypy_cache/",
    ".ruff_cache/",
    ".pytest_cache/",
)

IGNORE_FILES: tuple[str, ...] = (".gitignore", ".qpignore", ".dockerignore")


class IgnoreMatcher:
    """Combines built-in defaults with the project's ignore files."""

    def __init__(self, root: Path, patterns: list[str]) -> None:
        self._root = root.resolve()
        self._patterns = list(patterns)
        if pathspec is not None:
            self._spec = pathspec.PathSpec.from_lines("gitwildmatch", self._patterns)
        else:  # pragma: no cover - degraded fallback
            self._spec = None

    @classmethod
    def load(cls, root: Path, *, extra: list[str] | None = None) -> IgnoreMatcher:
        patterns: list[str] = list(DEFAULT_IGNORES)
        for name in IGNORE_FILES:
            f = root / name
            if f.is_file():
                patterns.extend(
                    line.strip()
                    for line in f.read_text(encoding="utf-8", errors="ignore").splitlines()
                    if line.strip() and not line.strip().startswith("#")
                )
        if extra:
            patterns.extend(extra)
        return cls(root, patterns)

    def is_ignored(self, path: Path) -> bool:
        try:
            rel = path.resolve().relative_to(self._root).as_posix()
        except ValueError:
            return False
        if path.is_dir() and not rel.endswith("/"):
            rel += "/"
        if self._spec is not None:
            return self._spec.match_file(rel)
        # Fallback: naive substring match.
        return any(pat.strip("/") in rel for pat in self._patterns)

    @property
    def patterns(self) -> list[str]:
        return list(self._patterns)
