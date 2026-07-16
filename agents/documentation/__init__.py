"""Documentation Agent — extracts module/function/class docstrings and
reports docstring coverage. Uses stdlib :mod:`ast` only (no LLM required).
"""
from __future__ import annotations

import ast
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


def _walk_module(path: Path) -> dict[str, Any]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return {"file": str(path), "error": "parse_failed",
                "documented": 0, "total": 0, "items": []}
    items: list[dict[str, Any]] = []
    documented = 0
    total = 0
    if ast.get_docstring(tree):
        documented += 1
    total += 1
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node)
            total += 1
            if doc:
                documented += 1
            items.append({
                "name": node.name,
                "kind": type(node).__name__,
                "line": node.lineno,
                "has_docstring": bool(doc),
            })
    return {"file": str(path), "documented": documented,
            "total": total, "items": items}


class _DocumentationExecutor(Executor):
    async def execute(self, ctx: AgentContext) -> Any:
        payload = ctx.task.input or {}
        path = Path(payload.get("path", ".")) if isinstance(payload, dict) else Path(payload)
        files = list(path.rglob("*.py")) if path.is_dir() else [path]
        per_file = [_walk_module(f) for f in files]
        total = sum(m["total"] for m in per_file)
        documented = sum(m["documented"] for m in per_file)
        coverage = (documented / total) if total else 1.0
        return {
            "path": str(path),
            "files_analyzed": len(files),
            "total_symbols": total,
            "documented_symbols": documented,
            "coverage": round(coverage, 4),
            "modules": per_file,
        }


class DocumentationAgent(Agent):
    def __init__(self, config: AgentConfig, **kwargs: Any) -> None:
        super().__init__(config, executor=_DocumentationExecutor(), **kwargs)

        async def _ast_ok() -> tuple[HealthStatus, str]:
            return (HealthStatus.HEALTHY, "ast module available")

        self.health.register("ast", _ast_ok)


def build_documentation_agent(*, name: str = "documentation-agent",
                              timeout_s: float | None = 120.0) -> DocumentationAgent:
    return DocumentationAgent(AgentConfig(
        name=name,
        description="Extracts docstrings and computes documentation coverage.",
        timeout_s=timeout_s,
        retry=RetryPolicy(max_attempts=1),
    ))


__all__ = ["DocumentationAgent", "build_documentation_agent"]
