"""Agent registry: name-keyed catalog of live :class:`Agent` instances."""
from __future__ import annotations

from typing import Iterator

from agents.framework.agent import Agent
from agents.framework.health import HealthReport


class AgentRegistry:
    """In-process catalog of runnable agents keyed by ``config.name``."""

    def __init__(self) -> None:
        self._agents: dict[str, Agent] = {}
        self._tags: dict[str, set[str]] = {}

    def register(self, agent: Agent, *, tags: list[str] | None = None) -> None:
        name = agent.config.name
        if name in self._agents:
            raise ValueError(f"agent already registered: {name}")
        self._agents[name] = agent
        self._tags[name] = set(tags or [])

    def unregister(self, name: str) -> Agent | None:
        self._tags.pop(name, None)
        return self._agents.pop(name, None)

    def get(self, name: str) -> Agent:
        try:
            return self._agents[name]
        except KeyError as exc:
            raise KeyError(f"agent not registered: {name}") from exc

    def has(self, name: str) -> bool:
        return name in self._agents

    def names(self) -> list[str]:
        return list(self._agents)

    def all(self) -> list[Agent]:
        return list(self._agents.values())

    def by_tag(self, tag: str) -> list[Agent]:
        return [self._agents[n] for n, tags in self._tags.items() if tag in tags]

    def __iter__(self) -> Iterator[Agent]:
        return iter(self._agents.values())

    def __len__(self) -> int:
        return len(self._agents)

    # --------------------------------------------------------------- lifecycle
    async def start_all(self) -> None:
        for a in self._agents.values():
            await a.start()

    async def stop_all(self) -> None:
        for a in self._agents.values():
            await a.stop()

    async def health_all(self) -> dict[str, HealthReport]:
        return {n: await a.check_health() for n, a in self._agents.items()}
