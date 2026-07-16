"""Event bus and listener protocol."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Awaitable, Callable, Protocol

from pydantic import BaseModel, ConfigDict, Field


class EventType(str, Enum):
    AGENT_STARTED = "agent.started"
    AGENT_STOPPED = "agent.stopped"
    TASK_RECEIVED = "task.received"
    TASK_STARTED = "task.started"
    TASK_SUCCEEDED = "task.succeeded"
    TASK_FAILED = "task.failed"
    TASK_RETRYING = "task.retrying"
    TASK_TIMEOUT = "task.timeout"
    HEALTH_CHANGED = "health.changed"
    CUSTOM = "custom"


class AgentEvent(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    type: EventType
    agent: str
    payload: dict[str, Any] = Field(default_factory=dict)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EventListener(Protocol):
    async def on_event(self, event: AgentEvent) -> None: ...


ListenerFn = Callable[[AgentEvent], Awaitable[None]]


class EventBus:
    """Async, fan-out event bus. Listeners can be objects implementing
    `EventListener` or async functions.
    """

    def __init__(self) -> None:
        self._listeners: list[EventListener | ListenerFn] = []
        self._by_type: dict[EventType, list[EventListener | ListenerFn]] = {}

    def subscribe(self, listener: EventListener | ListenerFn,
                  *, types: list[EventType] | None = None) -> None:
        if types is None:
            self._listeners.append(listener)
            return
        for t in types:
            self._by_type.setdefault(t, []).append(listener)

    def unsubscribe(self, listener: EventListener | ListenerFn) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)
        for lst in self._by_type.values():
            if listener in lst:
                lst.remove(listener)

    async def publish(self, event: AgentEvent) -> None:
        targets = list(self._listeners) + list(self._by_type.get(event.type, []))
        if not targets:
            return
        coros = []
        for l in targets:
            handler = l.on_event if hasattr(l, "on_event") else l
            coros.append(self._safe_call(handler, event))
        await asyncio.gather(*coros, return_exceptions=True)

    @staticmethod
    async def _safe_call(handler: Any, event: AgentEvent) -> None:
        try:
            await handler(event)
        except Exception:  # pragma: no cover
            import logging
            logging.getLogger("agent.events").exception(
                "listener failed for %s", event.type,
            )
