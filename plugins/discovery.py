"""Plugin discovery: entry points + on-disk plugin directories."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path

from plugins.manifest import PluginManifest

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "qp.plugins"
MANIFEST_FILENAME = "plugin.toml"


@dataclass(frozen=True)
class DiscoveredPlugin:
    manifest: PluginManifest
    source: str  # "entrypoint:<name>" or absolute path


def discover_entry_points(group: str = ENTRY_POINT_GROUP) -> list[DiscoveredPlugin]:
    """Discover plugins declared via `[project.entry-points."qp.plugins"]`.

    Each entry point value points to a module attribute yielding either a
    `PluginManifest` instance or a mapping accepted by `PluginManifest`.
    """
    out: list[DiscoveredPlugin] = []
    try:
        eps = entry_points(group=group)
    except TypeError:  # pragma: no cover
        eps = entry_points().get(group, [])  # type: ignore[assignment]
    for ep in eps:
        try:
            obj = ep.load()
            manifest = obj() if callable(obj) else obj
            if isinstance(manifest, dict):
                manifest = PluginManifest.model_validate(manifest)
            if not isinstance(manifest, PluginManifest):
                raise TypeError(f"entry point {ep.name!r} did not return a PluginManifest")
            out.append(DiscoveredPlugin(manifest=manifest, source=f"entrypoint:{ep.name}"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("plugin discovery (entrypoint) failed: %s (%s)", ep.name, exc)
    return out


def discover_directory(directory: str | Path) -> list[DiscoveredPlugin]:
    """Discover plugins from a filesystem directory of subfolders.

    Each subfolder must contain a `plugin.toml` at its root.
    """
    base = Path(directory)
    if not base.is_dir():
        return []
    out: list[DiscoveredPlugin] = []
    for child in sorted(base.iterdir()):
        manifest_path = child / MANIFEST_FILENAME
        if not manifest_path.is_file():
            continue
        try:
            manifest = PluginManifest.from_file(manifest_path)
            out.append(DiscoveredPlugin(manifest=manifest, source=str(manifest_path)))
        except Exception as exc:  # noqa: BLE001
            logger.warning("plugin discovery (dir) failed: %s (%s)", child, exc)
    return out


def discover_all(
    directories: list[str | Path] | None = None,
    *,
    entry_point_group: str = ENTRY_POINT_GROUP,
) -> list[DiscoveredPlugin]:
    plugins: list[DiscoveredPlugin] = list(discover_entry_points(entry_point_group))
    for d in directories or []:
        plugins.extend(discover_directory(d))
    return plugins
