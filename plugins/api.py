"""Plugin API surface: base class, context, lifecycle hooks."""
from __future__ import annotations

import logging
from abc import ABC
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from plugins.manifest import PluginManifest


class PluginState(str, Enum):
    INSTALLED = "installed"
    ENABLED = "enabled"
    DISABLED = "disabled"
    ERROR = "error"
    UNLOADED = "unloaded"


@dataclass
class PluginContext:
    """Runtime handle passed to plugins. Hosts subclass or extend as needed."""

    manifest: PluginManifest
    config: dict[str, Any] = field(default_factory=dict)
    services: dict[str, Any] = field(default_factory=dict)
    logger: logging.Logger = field(default_factory=lambda: logging.getLogger("qp.plugin"))

    def service(self, key: str) -> Any:
        if key not in self.services:
            raise KeyError(f"service not available to plugin: {key}")
        return self.services[key]


class Plugin(ABC):
    """Base class for plugins.

    Implement any of the async lifecycle hooks. All are optional; the manager
    calls only those that matter for the current transition.
    """

    #: filled by the loader before any lifecycle hook runs
    manifest: PluginManifest
    context: PluginContext

    async def on_load(self) -> None:
        """Called once after the plugin object is instantiated."""

    async def on_enable(self) -> None:
        """Called every time the plugin transitions to ENABLED."""

    async def on_disable(self) -> None:
        """Called every time the plugin transitions to DISABLED."""

    async def on_unload(self) -> None:
        """Called before the plugin object is dropped (unload/hot reload)."""

    async def on_config_change(self, new_config: dict[str, Any]) -> None:
        """Called when the host updates the plugin's config."""
