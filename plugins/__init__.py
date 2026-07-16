"""Plugin framework: discovery, loading, lifecycle, hot reload.

Legacy exports (`IPlugin`, `PluginMetadata`, `PluginRegistry` from `plugins.base`
/ `plugins.registry`) remain available for backwards compatibility. New code
should use `PluginManager` + `Plugin`.
"""
from __future__ import annotations

from plugins.api import Plugin, PluginContext, PluginState
from plugins.discovery import (
    DiscoveredPlugin,
    discover_all,
    discover_directory,
    discover_entry_points,
)
from plugins.errors import (
    PluginAlreadyRegisteredError,
    PluginDependencyError,
    PluginError,
    PluginIncompatibleError,
    PluginLoadError,
    PluginManifestError,
    PluginNotFoundError,
    PluginStateError,
)
from plugins.loader import check_compatibility, instantiate_plugin, reload_plugin_module
from plugins.manager import PluginManager
from plugins.manifest import FRAMEWORK_API_VERSION, PluginManifest
from plugins.registry_v2 import PluginRecord, PluginRegistry

__all__ = [
    "DiscoveredPlugin",
    "FRAMEWORK_API_VERSION",
    "Plugin",
    "PluginAlreadyRegisteredError",
    "PluginContext",
    "PluginDependencyError",
    "PluginError",
    "PluginIncompatibleError",
    "PluginLoadError",
    "PluginManager",
    "PluginManifest",
    "PluginManifestError",
    "PluginNotFoundError",
    "PluginRecord",
    "PluginRegistry",
    "PluginState",
    "PluginStateError",
    "check_compatibility",
    "discover_all",
    "discover_directory",
    "discover_entry_points",
    "instantiate_plugin",
    "reload_plugin_module",
]
