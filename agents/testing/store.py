"""Pluggable result stores for test runs, reports, generated tests, and
failure analyses."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Protocol

from agents.testing.analyzer import FailureAnalysis
from agents.testing.models import GeneratedTest, TestingReport, TestRunResult


class ResultStore(Protocol):
    async def save_run(self, run_id: str, result: TestRunResult) -> None: ...
    async def save_report(self, run_id: str, report: TestingReport) -> None: ...
    async def save_generated(self, run_id: str, generated: GeneratedTest) -> None: ...
    async def save_analyses(
        self, run_id: str, analyses: list[FailureAnalysis],
    ) -> None: ...
    async def load_run(self, run_id: str) -> TestRunResult | None: ...
    async def list_runs(self) -> list[str]: ...


class InMemoryResultStore:
    def __init__(self) -> None:
        self._runs: dict[str, TestRunResult] = {}
        self._reports: dict[str, list[TestingReport]] = {}
        self._generated: dict[str, list[GeneratedTest]] = {}
        self._analyses: dict[str, list[FailureAnalysis]] = {}
        self._lock = asyncio.Lock()

    async def save_run(self, run_id, result):
        async with self._lock:
            self._runs[run_id] = result

    async def save_report(self, run_id, report):
        async with self._lock:
            self._reports.setdefault(run_id, []).append(report)

    async def save_generated(self, run_id, generated):
        async with self._lock:
            self._generated.setdefault(run_id, []).append(generated)

    async def save_analyses(self, run_id, analyses):
        async with self._lock:
            self._analyses.setdefault(run_id, []).extend(analyses)

    async def load_run(self, run_id):
        async with self._lock:
            return self._runs.get(run_id)

    async def list_runs(self):
        async with self._lock:
            return list(self._runs.keys())


class FileResultStore:
    """Persists artefacts to ``<root>/<run_id>/{result,report,generated,analyses}.*``."""

    def __init__(self, root: str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    async def save_run(self, run_id: str, result: TestRunResult) -> None:
        d = self._dir(run_id)
        (d / "result.json").write_text(
            json.dumps(result.model_dump(mode="json"), indent=2, default=str),
            encoding="utf-8",
        )

    async def save_report(self, run_id: str, report: TestingReport) -> None:
        d = self._dir(run_id)
        ext = {"markdown": "md", "json": "json", "junit": "xml"}[report.format.value]
        (d / f"report.{ext}").write_text(report.content, encoding="utf-8")

    async def save_generated(self, run_id: str, generated: GeneratedTest) -> None:
        d = self._dir(run_id) / "generated"
        d.mkdir(parents=True, exist_ok=True)
        name = Path(generated.source_path).stem or "test"
        (d / f"test_{name}.py").write_text(generated.code, encoding="utf-8")
        (d / f"test_{name}.meta.json").write_text(
            json.dumps(generated.model_dump(mode="json"), indent=2, default=str),
            encoding="utf-8",
        )

    async def save_analyses(
        self, run_id: str, analyses: list[FailureAnalysis],
    ) -> None:
        d = self._dir(run_id)
        (d / "analyses.json").write_text(
            json.dumps([a.model_dump(mode="json") for a in analyses],
                       indent=2, default=str),
            encoding="utf-8",
        )

    async def load_run(self, run_id: str) -> TestRunResult | None:
        p = self._dir(run_id) / "result.json"
        if not p.exists():
            return None
        return TestRunResult.model_validate_json(p.read_text(encoding="utf-8"))

    async def list_runs(self) -> list[str]:
        return sorted(d.name for d in self.root.iterdir() if d.is_dir())

    def _dir(self, run_id: str) -> Path:
        d = self.root / run_id
        d.mkdir(parents=True, exist_ok=True)
        return d

