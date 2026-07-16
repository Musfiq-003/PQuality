"""Per-run agent context (task-scoped view of memory, logger, events)."""
from __future__ import annotations

from typing import Any

from agents.framework.events import EventBus
from agents.framework.logger import AgentLogger
from agents.framework.memory import Memory, MemoryItem
from agents.framework.models import Task


class AgentContext:
    """Handed to the executor and every tool. Task-scoped."""

    def __init__(
        self,
        *,
        agent: str,
        task: Task,
        memory: Memory,
        logger: AgentLogger,
        events: EventBus,
        state: dict[str, Any] | None = None,
    ) -> None:
        self.agent = agent
        self.task = task
        self.memory = memory
        self.logger = logger
        self.events = events
        self.state: dict[str, Any] = state or {}

    async def remember(self, key: str, value: Any, *tags: str) -> None:
        await self.memory.remember(MemoryItem(key=key, value=value, tags=list(tags)))

    async def recall(self, key: str, default: Any = None) -> Any:
        item = await self.memory.recall(key)
        return item.value if item else default
