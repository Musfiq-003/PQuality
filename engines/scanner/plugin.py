"""Scanner plugin contract and registry.

Each detector implements `ScannerPlugin` and mutates a `ScanContext`.
Plugins are discovered from:
  1. Built-in detectors registered in `engines.scanner.detectors`.
  2. Third-party entry points in the `qp.scanner_plugins` group.
"""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from importlib.metadata import entry_points
from pathlib import Path
from typing import ClassVar

from engines.scanner.ignore import IgnoreMatcher
from engines.scanner.models import PluginDiagnostic, ScanResult

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "qp.scanner_plugins"


@dataclass
class ScanContext:
    """Mutable state passed to every plugin."""

    root: Path
    matcher: IgnoreMatcher
    result: ScanResult
    files: list[Path] = field(default_factory=list)
    options: dict = field(default_factory=dict)


class ScannerPlugin(ABC):
    name: ClassVar[str]
    order: ClassVar[int] = 100  # lower runs earlier

    @abstractmethod
    def run(self, ctx: ScanContext) -> None: ...

    def enabled(self, ctx: ScanContext) -> bool:  # override to gate
        return True


class ScannerPluginRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, ScannerPlugin] = {}

    def register(self, plugin: ScannerPlugin) -> None:
        if plugin.name in self._plugins:
            raise ValueError(f"scanner plugin already registered: {plugin.name}")
        self._plugins[plugin.name] = plugin

    def unregister(self, name: str) -> None:
        self._plugins.pop(name, None)

    def all(self) -> list[ScannerPlugin]:
        return sorted(self._plugins.values(), key=lambda p: (p.order, p.name))

    def load_entry_points(self) -> list[str]:
        loaded: list[str] = []
        try:
            eps = entry_points(group=ENTRY_POINT_GROUP)
        except TypeError:  # pragma: no cover
            eps = entry_points().get(ENTRY_POINT_GROUP, [])  # type: ignore[assignment]
        for ep in eps:
            try:
                plugin_cls = ep.load()
                self.register(plugin_cls())
                loaded.append(ep.name)
            except Exception as exc:  # noqa: BLE001
                logger.warning("scanner plugin failed to load: %s (%s)", ep.name, exc)
        return loaded

    def execute(self, ctx: ScanContext) -> list[PluginDiagnostic]:
        diags: list[PluginDiagnostic] = []
        for plugin in self.all():
            start = time.perf_counter()
            if not plugin.enabled(ctx):
                diags.append(
                    PluginDiagnostic(
                        plugin=plugin.name,
                        status="skipped",
                        duration_ms=0.0,
                        message="disabled",
                    )
                )
                continue
            try:
                plugin.run(ctx)
                diags.append(
                    PluginDiagnostic(
                        plugin=plugin.name,
                        status="ok",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                logger.exception("scanner plugin failed: %s", plugin.name)
                diags.append(
                    PluginDiagnostic(
                        plugin=plugin.name,
                        status="error",
                        duration_ms=(time.perf_counter() - start) * 1000,
                        message=str(exc),
                    )
                )
        return diags
