"""ProjectScanner: orchestrates discovery + detector plugins."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from engines.scanner.detectors import BUILTIN_DETECTORS
from engines.scanner.ignore import IgnoreMatcher
from engines.scanner.models import ProjectInfo, ScanResult
from engines.scanner.plugin import ScanContext, ScannerPluginRegistry
from engines.scanner.walker import walk_files


class ProjectScanner:
    """Discover a project and populate a `ScanResult` via detector plugins."""

    def __init__(
        self,
        *,
        registry: ScannerPluginRegistry | None = None,
        load_entry_points: bool = True,
        extra_ignore: list[str] | None = None,
    ) -> None:
        self.registry = registry or ScannerPluginRegistry()
        for cls in BUILTIN_DETECTORS:
            if cls.name not in {p.name for p in self.registry.all()}:
                self.registry.register(cls())
        if load_entry_points:
            self.registry.load_entry_points()
        self._extra_ignore = extra_ignore or []

    def scan(
        self,
        root: str | Path,
        *,
        options: dict | None = None,
    ) -> ScanResult:
        root_path = Path(root).resolve()
        if not root_path.exists() or not root_path.is_dir():
            raise NotADirectoryError(f"scan root is not a directory: {root_path}")

        matcher = IgnoreMatcher.load(root_path, extra=self._extra_ignore)
        result = ScanResult(
            project=ProjectInfo(
                name=root_path.name,
                root=str(root_path),
                detected_at=datetime.now(tz=timezone.utc),
            )
        )
        files = list(walk_files(root_path, matcher))
        ctx = ScanContext(
            root=root_path,
            matcher=matcher,
            result=result,
            files=files,
            options=options or {},
        )
        result.diagnostics = self.registry.execute(ctx)
        result.stats.setdefault("file_count", len(files))
        return result

    def scan_to_dict(self, root: str | Path, *, options: dict | None = None) -> dict:
        return self.scan(root, options=options).model_dump(mode="json")
