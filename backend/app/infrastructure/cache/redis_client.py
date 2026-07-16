"""Async Redis client wrapper."""
from __future__ import annotations

import redis.asyncio as redis


class RedisClient:
    def __init__(self, url: str) -> None:
        self._client: redis.Redis = redis.from_url(str(url), decode_responses=True)

    @property
    def client(self) -> redis.Redis:
        return self._client

    async def ping(self) -> bool:
        return await self._client.ping()

    async def close(self) -> None:
        await self._client.aclose()
