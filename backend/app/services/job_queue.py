"""Redis-backed FIFO job queue.

Producer pushes ``job_id`` strings onto ``qp:jobs``; a worker pops with
``BRPOP``. Deliberately minimal — no priority, no ack, no visibility timeout —
because the orchestrator handles retries per-task and the DB tracks job
status.
"""
from __future__ import annotations

from typing import Awaitable

from redis.asyncio import Redis

QUEUE_KEY = "qp:jobs"


class JobQueue:
    def __init__(self, redis: Redis, *, key: str = QUEUE_KEY) -> None:
        self._redis = redis
        self._key = key

    async def enqueue(self, job_id: str) -> None:
        await self._redis.lpush(self._key, job_id)

    async def dequeue(self, *, timeout: int = 0) -> str | None:
        res: Awaitable | tuple[str, str] | None = await self._redis.brpop(
            [self._key], timeout=timeout
        )
        if res is None:
            return None
        _, value = res  # type: ignore[misc]
        return value

    async def size(self) -> int:
        return int(await self._redis.llen(self._key))
