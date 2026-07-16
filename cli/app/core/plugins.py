"""Plugin loading via Python entry points (`qp.plugins` group).

Third-party packages register subcommands by exposing a callable that
receives the root Typer app:

    [project.entry-points."qp.plugins"]
    my_plugin = "my_pkg.cli:register"
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from importlib.metadata import entry_points
from typing import Callable

import typer

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "qp.plugins"


@dataclass
class LoadedPlugin:
    name: str
    module: str
    ok: bool
    error: str | None = None


def discover_plugins() -> list[LoadedPlugin]:
    results: list[LoadedPlugin] = []
    try:
        eps = entry_points(group=ENTRY_POINT_GROUP)
    except TypeError:  # pragma: no cover - older importlib.metadata
        eps = entry_points().get(ENTRY_POINT_GROUP, [])  # type: ignore[assignment]
    for ep in eps:
        results.append(LoadedPlugin(name=ep.name, module=ep.value, ok=True))
    return results


def load_plugins(app: typer.Typer) -> list[LoadedPlugin]:
    """Discover and register every plugin. Failures are isolated."""
    loaded: list[LoadedPlugin] = []
    try:
        eps = entry_points(group=ENTRY_POINT_GROUP)
    except TypeError:  # pragma: no cover
        eps = entry_points().get(ENTRY_POINT_GROUP, [])  # type: ignore[assignment]
    for ep in eps:
        try:
            register: Callable[[typer.Typer], None] = ep.load()
            register(app)
            loaded.append(LoadedPlugin(name=ep.name, module=ep.value, ok=True))
            logger.info("plugin loaded: %s", ep.name)
        except Exception as exc:  # noqa: BLE001
            loaded.append(
                LoadedPlugin(name=ep.name, module=ep.value, ok=False, error=str(exc))
            )
            logger.warning("plugin failed: %s (%s)", ep.name, exc)
    return loaded
