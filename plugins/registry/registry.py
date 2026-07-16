"""In-process plugin registry."""
from __future__ import annotations

from plugins.base import IPlugin


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, IPlugin] = {}

    def register(self, plugin: IPlugin) -> None:
        name = plugin.metadata.name
        if name in self._plugins:
            raise ValueError(f"Plugin already registered: {name}")
        self._plugins[name] = plugin

    def get(self, name: str) -> IPlugin | None:
        return self._plugins.get(name)

    def all(self) -> list[IPlugin]:
        return list(self._plugins.values())
