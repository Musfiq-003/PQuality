"""Report persistence — in-memory and filesystem stores."""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Protocol

from engines.report.models import Report, ReportFormat


class ReportStore(Protocol):
    async def save(self, report: Report) -> None: ...
    async def get(self, report_id: str) -> Report | None: ...
    async def list(self, *, project: str | None = None) -> list[Report]: ...


class InMemoryReportStore:
    def __init__(self) -> None:
        self._reports: dict[str, Report] = {}

    async def save(self, report: Report) -> None:
        self._reports[report.id] = report

    async def get(self, report_id: str) -> Report | None:
        return self._reports.get(report_id)

    async def list(self, *, project: str | None = None) -> list[Report]:
        items = list(self._reports.values())
        if project:
            items = [r for r in items if r.project == project]
        return sorted(items, key=lambda r: r.generated_at, reverse=True)


class FileReportStore:
    """Writes report metadata as JSON and each artifact as its own file."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _dir(self, report_id: str) -> Path:
        d = self.root / report_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    async def save(self, report: Report) -> None:
        d = self._dir(report.id)
        (d / "report.json").write_text(
            json.dumps(report.model_dump(mode="json"), indent=2, default=str),
            encoding="utf-8",
        )
        for a in report.artifacts:
            path = d / a.filename
            if a.content is not None:
                path.write_text(a.content, encoding="utf-8")
            elif a.content_b64 is not None:
                path.write_bytes(base64.b64decode(a.content_b64))

    async def get(self, report_id: str) -> Report | None:
        f = self.root / report_id / "report.json"
        if not f.exists():
            return None
        return Report.model_validate(json.loads(f.read_text("utf-8")))

    async def list(self, *, project: str | None = None) -> list[Report]:
        out: list[Report] = []
        for child in self.root.iterdir():
            if child.is_dir() and (child / "report.json").exists():
                r = Report.model_validate(json.loads((child / "report.json").read_text("utf-8")))
                if project is None or r.project == project:
                    out.append(r)
        return sorted(out, key=lambda r: r.generated_at, reverse=True)
