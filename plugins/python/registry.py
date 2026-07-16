"""Helpers to register the Python plugin with the shared PluginManager.

The Workflow Engine (via ``python_quality`` engine adapter) calls
``get_or_register_python_plugin()`` to obtain the plugin's already-wired
service surface — instead of re-instantiating the analyzer on each run.
"""
from __future__ import annotations

from threading import Lock

from plugins.api import PluginState
from plugins.errors import PluginNotFoundError
from plugins.manager import PluginManager
from plugins.python.plugin import manifest as python_manifest
from plugins.registry_v2 import PluginRecord

_MANAGER: PluginManager | None = None
_LOCK = Lock()


def get_manager() -> PluginManager:
    """Return the process-wide plugin manager, creating it on demand."""
    global _MANAGER
    with _LOCK:
        if _MANAGER is None:
            _MANAGER = PluginManager()
        return _MANAGER


def get_or_register_python_plugin() -> PluginRecord:
    """Install + enable the python plugin idempotently and return its record."""
    manager = get_manager()
    m = python_manifest()
    try:
        record = manager.registry.get(m.name)
    except PluginNotFoundError:
        record = manager.install(m, source="builtin")
    if record.state is not PluginState.ENABLED:
        manager.enable(m.name)
    return record
