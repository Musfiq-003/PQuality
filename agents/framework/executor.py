"""Executor abstraction with middleware pipeline."""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Protocol

from agents.framework.context import AgentContext


ExecuteFn = Callable[[AgentContext], Awaitable[Any]]


class Executor(Protocol):
    """Something that turns a task-scoped context into a result value."""

    async def execute(self, ctx: AgentContext) -> Any: ...


class ExecutorMiddleware(Protocol):
    """Wraps an executor call. Composable, similar to ASGI middleware."""

    async def __call__(self, ctx: AgentContext, call_next: ExecuteFn) -> Any: ...


class _Pipeline:
    def __init__(self, executor: Executor,
                 middleware: list[ExecutorMiddleware]) -> None:
        self._executor = executor
        self._middleware = list(middleware)

    async def run(self, ctx: AgentContext) -> Any:
        async def base(c: AgentContext) -> Any:
            return await self._executor.execute(c)

        call_next: ExecuteFn = base
        for mw in reversed(self._middleware):
            prev = call_next

            async def wrapped(c: AgentContext, _mw=mw, _next=prev) -> Any:
                return await _mw(c, _next)

            call_next = wrapped
        return await call_next(ctx)
