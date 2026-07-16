"""Pluggable result stores."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Protocol

from engines.testing.models import RunResult


class ResultStore(Protocol):
    async def save(self, result: RunResult) -> None: ...
    async def load(self, run_id: str) -> RunResult | None: ...
    async def list_runs(self) -> list[str]: ...


class InMemoryResultStore:
    def __init__(self) -> None:
        self._runs: dict[str, RunResult] = {}
        self._lock = asyncio.Lock()

    async def save(self, result: RunResult) -> None:
        async with self._lock:
            self._runs[result.run_id] = result

    async def load(self, run_id: str) -> RunResult | None:
        async with self._lock:
            return self._runs.get(run_id)

    async def list_runs(self) -> list[str]:
        async with self._lock:
            return list(self._runs.keys())


class FileResultStore:
    """Writes `<root>/<run_id>.json` per run."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    async def save(self, result: RunResult) -> None:
        (self.root / f"{result.run_id}.json").write_text(
            json.dumps(result.model_dump(mode="json"), indent=2, default=str),
            encoding="utf-8",
        )

    async def load(self, run_id: str) -> RunResult | None:
        p = self.root / f"{run_id}.json"
        if not p.exists():
            return None
        return RunResult.model_validate_json(p.read_text(encoding="utf-8"))

    async def list_runs(self) -> list[str]:
        return sorted(p.stem for p in self.root.glob("*.json"))
