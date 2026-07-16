"""Redis-backed job queue helper used by workers.

Thin wrapper over `redis.asyncio` so worker code doesn't import
FastAPI application internals.
"""
from __future__ import annotations

import redis.asyncio as redis

QUEUE_KEY = "qp:jobs"


def open_queue(url: str) -> redis.Redis:
    return redis.from_url(url, decode_responses=True)


async def enqueue(client: redis.Redis, job_id: str, *, key: str = QUEUE_KEY) -> None:
    await client.lpush(key, job_id)


async def dequeue(
    client: redis.Redis, *, key: str = QUEUE_KEY, timeout: int = 5
) -> str | None:
    res = await client.brpop([key], timeout=timeout)
    if res is None:
        return None
    _, value = res
    return value
