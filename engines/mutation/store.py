"""Pluggable stores for mutation reports."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Protocol

from engines.mutation.models import MutationReport


class MutationStore(Protocol):
    async def save(self, report: MutationReport) -> None: ...
    async def load(self, run_id: str) -> MutationReport | None: ...
    async def list_runs(self) -> list[str]: ...


class InMemoryMutationStore:
    def __init__(self) -> None:
        self._runs: dict[str, MutationReport] = {}
        self._lock = asyncio.Lock()

    async def save(self, report: MutationReport) -> None:
        async with self._lock:
            self._runs[report.run_id] = report

    async def load(self, run_id: str) -> MutationReport | None:
        async with self._lock:
            return self._runs.get(run_id)

    async def list_runs(self) -> list[str]:
        async with self._lock:
            return list(self._runs.keys())


class FileMutationStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    async def save(self, report: MutationReport) -> None:
        d = self.root / report.run_id
        d.mkdir(parents=True, exist_ok=True)
        (d / "report.json").write_text(
            json.dumps(report.model_dump(mode="json"), indent=2, default=str),
            encoding="utf-8",
        )
        ext = "md" if report.format == "markdown" else report.format
        (d / f"report.{ext}").write_text(report.content, encoding="utf-8")

    async def load(self, run_id: str) -> MutationReport | None:
        p = self.root / run_id / "report.json"
        if not p.exists():
            return None
        return MutationReport.model_validate_json(p.read_text(encoding="utf-8"))

    async def list_runs(self) -> list[str]:
        return sorted(d.name for d in self.root.iterdir() if d.is_dir())
