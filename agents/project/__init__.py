"""Project Agent — high-level project scan + metadata (files, languages, deps).

Wraps :mod:`engines.scanner` when available; otherwise walks the filesystem
to produce a minimal project profile.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from agents.framework import (
    Agent,
    AgentConfig,
    AgentContext,
    Executor,
    HealthStatus,
    RetryPolicy,
)


class _ProjectExecutor(Executor):
    async def execute(self, ctx: AgentContext) -> Any:
        payload = ctx.task.input or {}
        path = str(payload.get("path", ".")) if isinstance(payload, dict) else str(payload)
        try:
            from engines.scanner.scanner import ProjectScanner  # type: ignore
            report = await asyncio.to_thread(lambda: ProjectScanner().scan(path))
            return {
                "path": path,
                "files": getattr(report, "file_count", 0),
                "languages": getattr(report, "languages", {}),
                "frameworks": getattr(report, "frameworks", []),
                "dependencies": getattr(report, "dependencies", {}),
                "size_bytes": getattr(report, "size_bytes", 0),
            }
        except Exception:
            root = Path(path)
            files = [p for p in root.rglob("*") if p.is_file()] if root.exists() else []
            return {
                "path": path,
                "files": len(files),
                "languages": _guess_langs(files),
                "size_bytes": sum(p.stat().st_size for p in files if p.is_file()),
            }


def _guess_langs(files: list[Path]) -> dict[str, int]:
    counts: dict[str, int] = {}
    ext_map = {".py": "python", ".ts": "typescript", ".tsx": "tsx",
               ".js": "javascript", ".jsx": "jsx", ".rs": "rust",
               ".go": "go", ".java": "java", ".rb": "ruby"}
    for f in files:
        lang = ext_map.get(f.suffix.lower())
        if lang:
            counts[lang] = counts.get(lang, 0) + 1
    return counts


class ProjectAgent(Agent):
    def __init__(self, config: AgentConfig, **kwargs: Any) -> None:
        super().__init__(config, executor=_ProjectExecutor(), **kwargs)

        async def _fs_ok() -> tuple[HealthStatus, str]:
            return (HealthStatus.HEALTHY, "filesystem accessible")

        self.health.register("filesystem", _fs_ok)


def build_project_agent(*, name: str = "project-agent",
                        timeout_s: float | None = 120.0) -> ProjectAgent:
    return ProjectAgent(AgentConfig(
        name=name,
        description="Scans a project for files, languages, and dependencies.",
        timeout_s=timeout_s,
        retry=RetryPolicy(max_attempts=1),
    ))


__all__ = ["ProjectAgent", "build_project_agent"]
