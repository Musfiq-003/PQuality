"""Plugin loader: imports the target module and instantiates the Plugin."""
from __future__ import annotations

import importlib
import logging
import sys
from typing import Any

from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version

from plugins.api import Plugin
from plugins.errors import PluginIncompatibleError, PluginLoadError
from plugins.manifest import FRAMEWORK_API_VERSION, PluginManifest

logger = logging.getLogger(__name__)


def check_compatibility(manifest: PluginManifest, framework_version: str = FRAMEWORK_API_VERSION) -> None:
    try:
        spec = SpecifierSet(manifest.api)
        version = Version(framework_version)
    except InvalidVersion as e:
        raise PluginIncompatibleError(f"invalid framework version: {framework_version}") from e
    except Exception as e:  # noqa: BLE001
        raise PluginIncompatibleError(f"invalid api range {manifest.api!r}: {e}") from e
    if version not in spec:
        raise PluginIncompatibleError(
            f"plugin {manifest.name} requires framework api {manifest.api}, "
            f"host provides {framework_version}"
        )


def _resolve_entry_point(entry_point: str) -> Any:
    module_path, attr = entry_point.split(":", 1)
    try:
        module = importlib.import_module(module_path)
    except Exception as e:  # noqa: BLE001
        raise PluginLoadError(f"cannot import {module_path!r}: {e}") from e
    if not hasattr(module, attr):
        raise PluginLoadError(f"{module_path!r} has no attribute {attr!r}")
    return getattr(module, attr)


def instantiate_plugin(manifest: PluginManifest) -> Plugin:
    """Import the entry point and instantiate the plugin."""
    check_compatibility(manifest)
    target = _resolve_entry_point(manifest.entry_point)
    try:
        instance = target() if callable(target) else target
    except Exception as e:  # noqa: BLE001
        raise PluginLoadError(f"plugin {manifest.name} failed to instantiate: {e}") from e
    if not isinstance(instance, Plugin):
        raise PluginLoadError(
            f"plugin {manifest.name} entry point did not return a Plugin instance "
            f"(got {type(instance).__name__})"
        )
    instance.manifest = manifest
    return instance


def reload_plugin_module(manifest: PluginManifest) -> None:
    """Reload the Python module backing a plugin. Used for hot reload."""
    module_path = manifest.entry_point.split(":", 1)[0]
    module = sys.modules.get(module_path)
    if module is None:
        importlib.import_module(module_path)
        return
    try:
        importlib.reload(module)
    except Exception as e:  # noqa: BLE001
        raise PluginLoadError(f"hot reload failed for {module_path!r}: {e}") from e
