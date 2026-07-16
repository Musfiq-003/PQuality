"""Plugin architecture for the Agent Framework.

A plugin is any object implementing `AgentPlugin.setup(agent)` which is
invoked once when the plugin is attached. Plugins can register executor
middleware, event listeners, health checks, or swap memory backends.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:  # avoid circular import at runtime
    from agents.framework.agent import Agent


class AgentPlugin(Protocol):
    name: str

    def setup(self, agent: "Agent") -> None: ...
    def teardown(self, agent: "Agent") -> None: ...  # optional


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, AgentPlugin] = {}

    def register(self, plugin: AgentPlugin) -> None:
        if plugin.name in self._plugins:
            raise ValueError(f"Plugin already registered: {plugin.name!r}")
        self._plugins[plugin.name] = plugin

    def unregister(self, name: str) -> AgentPlugin | None:
        return self._plugins.pop(name, None)

    def get(self, name: str) -> AgentPlugin | None:
        return self._plugins.get(name)

    def all(self) -> list[AgentPlugin]:
        return list(self._plugins.values())
