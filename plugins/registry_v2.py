"""Plugin registry: tracks installed plugins and their state."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from plugins.api import Plugin, PluginContext, PluginState
from plugins.errors import PluginAlreadyRegisteredError, PluginNotFoundError
from plugins.manifest import PluginManifest


@dataclass
class PluginRecord:
    manifest: PluginManifest
    context: PluginContext
    instance: Plugin | None
    state: PluginState = PluginState.INSTALLED
    source: str = ""
    installed_at: datetime = None  # type: ignore[assignment]
    last_error: str | None = None

    def __post_init__(self) -> None:
        if self.installed_at is None:
            self.installed_at = datetime.now(tz=timezone.utc)


class PluginRegistry:
    """In-memory registry of installed plugins keyed by name."""

    def __init__(self) -> None:
        self._records: dict[str, PluginRecord] = {}

    # -- Mutation ----------------------------------------------------------

    def add(self, record: PluginRecord) -> None:
        if record.manifest.name in self._records:
            raise PluginAlreadyRegisteredError(record.manifest.name)
        self._records[record.manifest.name] = record

    def remove(self, name: str) -> PluginRecord:
        record = self._records.pop(name, None)
        if record is None:
            raise PluginNotFoundError(name)
        return record

    def replace(self, record: PluginRecord) -> None:
        self._records[record.manifest.name] = record

    # -- Query -------------------------------------------------------------

    def get(self, name: str) -> PluginRecord:
        rec = self._records.get(name)
        if rec is None:
            raise PluginNotFoundError(name)
        return rec

    def contains(self, name: str) -> bool:
        return name in self._records

    def all(self) -> list[PluginRecord]:
        return list(self._records.values())

    def by_state(self, state: PluginState) -> list[PluginRecord]:
        return [r for r in self._records.values() if r.state is state]

    def by_kind(self, kind: str) -> list[PluginRecord]:
        return [r for r in self._records.values() if r.manifest.kind == kind]
