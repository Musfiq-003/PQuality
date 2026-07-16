"""Async retry with exponential backoff + jitter."""
from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass
from typing import Awaitable, Callable, TypeVar

from llm.errors import LLMError

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class RetryPolicy:
    max_attempts: int = 3
    initial_delay: float = 0.5
    max_delay: float = 30.0
    multiplier: float = 2.0
    jitter: float = 0.25  # +/- fraction of the delay


async def retry_async(
    fn: Callable[[], Awaitable[T]],
    *,
    policy: RetryPolicy,
    provider: str = "?",
) -> T:
    attempt = 0
    delay = policy.initial_delay
    last_exc: Exception | None = None
    while attempt < policy.max_attempts:
        attempt += 1
        try:
            return await fn()
        except LLMError as exc:
            last_exc = exc
            if not exc.retriable or attempt >= policy.max_attempts:
                raise
        except (asyncio.TimeoutError, ConnectionError) as exc:
            last_exc = exc
            if attempt >= policy.max_attempts:
                raise
        jitter = 1.0 + random.uniform(-policy.jitter, policy.jitter)
        sleep_for = min(policy.max_delay, delay * jitter)
        logger.info(
            "llm.retry", extra={"provider": provider, "attempt": attempt, "sleep_s": sleep_for}
        )
        await asyncio.sleep(sleep_for)
        delay = min(policy.max_delay, delay * policy.multiplier)
    assert last_exc is not None
    raise last_exc
