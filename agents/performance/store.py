"""Pluggable stores for performance results and reports."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Protocol

from agents.performance.models import PerfRecommendation, PerfReport, PerfResult


class PerfStore(Protocol):
    async def save_result(self, run_id: str, result: PerfResult) -> None: ...
    async def save_recommendations(
        self, run_id: str, recs: list[PerfRecommendation]) -> None: ...
    async def save_report(self, run_id: str, report: PerfReport) -> None: ...
    async def load_result(self, run_id: str) -> PerfResult | None: ...
    async def list_runs(self) -> list[str]: ...


class InMemoryPerfStore:
    def __init__(self) -> None:
        self._results: dict[str, PerfResult] = {}
        self._recs: dict[str, list[PerfRecommendation]] = {}
        self._reports: dict[str, list[PerfReport]] = {}
        self._lock = asyncio.Lock()

    async def save_result(self, run_id, result):
        async with self._lock:
            self._results[run_id] = result

    async def save_recommendations(self, run_id, recs):
        async with self._lock:
            self._recs[run_id] = list(recs)

    async def save_report(self, run_id, report):
        async with self._lock:
            self._reports.setdefault(run_id, []).append(report)

    async def load_result(self, run_id):
        async with self._lock:
            return self._results.get(run_id)

    async def list_runs(self):
        async with self._lock:
            return list(self._results.keys())


class FilePerfStore:
    """Persists artifacts to `<root>/<run_id>/…`."""

    def __init__(self, root: str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _dir(self, run_id: str) -> Path:
        d = self.root / run_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    async def save_result(self, run_id, result):
        (self._dir(run_id) / "result.json").write_text(
            json.dumps(result.model_dump(mode="json"), indent=2, default=str),
            encoding="utf-8",
        )

    async def save_recommendations(self, run_id, recs):
        (self._dir(run_id) / "recommendations.json").write_text(
            json.dumps([r.model_dump(mode="json") for r in recs],
                       indent=2, default=str), encoding="utf-8",
        )

    async def save_report(self, run_id, report):
        ext = "md" if report.format.value == "markdown" else "json"
        (self._dir(run_id) / f"report.{ext}").write_text(
            report.content, encoding="utf-8",
        )

    async def load_result(self, run_id):
        p = self._dir(run_id) / "result.json"
        if not p.exists():
            return None
        return PerfResult.model_validate_json(p.read_text(encoding="utf-8"))

    async def list_runs(self):
        return sorted(d.name for d in self.root.iterdir() if d.is_dir())
