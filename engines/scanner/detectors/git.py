"""Git repository detection using `git` if available, else `.git` inspection."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from engines.scanner.models import GitInfo
from engines.scanner.plugin import ScanContext, ScannerPlugin


class GitDetector(ScannerPlugin):
    name = "git"
    order = 40

    def run(self, ctx: ScanContext) -> None:
        ctx.result.git = self._detect(ctx.root)

    @staticmethod
    def _detect(root: Path) -> GitInfo:
        git_dir = _find_git_dir(root)
        if git_dir is None:
            return GitInfo(is_repo=False)

        if shutil.which("git") is None:
            return GitInfo(is_repo=True, root=str(git_dir.parent))

        def _run(*args: str) -> str | None:
            try:
                out = subprocess.run(
                    ["git", "-C", str(root), *args],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                return out.stdout.strip() if out.returncode == 0 else None
            except (OSError, subprocess.SubprocessError):
                return None

        branch = _run("rev-parse", "--abbrev-ref", "HEAD")
        commit = _run("rev-parse", "HEAD")
        remote = _run("config", "--get", "remote.origin.url")
        status = _run("status", "--porcelain")
        return GitInfo(
            is_repo=True,
            root=str(git_dir.parent),
            branch=branch,
            commit=commit,
            remote=remote,
            dirty=(bool(status) if status is not None else None),
        )


def _find_git_dir(start: Path) -> Path | None:
    for parent in [start, *start.parents]:
        candidate = parent / ".git"
        if candidate.exists():
            return candidate
    return None
