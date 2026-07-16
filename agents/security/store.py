"""Pluggable stores for security scan results and reports."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Protocol

from agents.security.models import ScanResult, SecurityReport


class SecurityStore(Protocol):
    async def save_result(self, run_id: str, result: ScanResult) -> None: ...
    async def save_report(self, run_id: str, report: SecurityReport) -> None: ...
    async def load_result(self, run_id: str) -> ScanResult | None: ...
    async def list_runs(self) -> list[str]: ...


class InMemorySecurityStore:
    def __init__(self) -> None:
        self._results: dict[str, ScanResult] = {}
        self._reports: dict[str, list[SecurityReport]] = {}
        self._lock = asyncio.Lock()

    async def save_result(self, run_id, result):
        async with self._lock:
            self._results[run_id] = result

    async def save_report(self, run_id, report):
        async with self._lock:
            self._reports.setdefault(run_id, []).append(report)

    async def load_result(self, run_id):
        async with self._lock:
            return self._results.get(run_id)

    async def list_runs(self):
        async with self._lock:
            return list(self._results.keys())


class FileSecurityStore:
    """Persists results to `<root>/<run_id>/{result.json, report.*}`."""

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

    async def save_report(self, run_id, report):
        ext = {"markdown": "md", "json": "json", "sarif": "sarif"}[report.format.value]
        (self._dir(run_id) / f"report.{ext}").write_text(
            report.content, encoding="utf-8",
        )

    async def load_result(self, run_id):
        p = self._dir(run_id) / "result.json"
        if not p.exists():
            return None
        return ScanResult.model_validate_json(p.read_text(encoding="utf-8"))

    async def list_runs(self):
        return sorted(d.name for d in self.root.iterdir() if d.is_dir())
