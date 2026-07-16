"""`TestingEngine` façade."""
from __future__ import annotations

import asyncio
import importlib.util
from typing import Iterable

from engines.testing.models import (
    EngineCapabilities,
    RunRequest,
    RunResult,
)
from engines.testing.runner import ParallelPytestRunner
from engines.testing.store import InMemoryResultStore, ResultStore


def _has(mod: str) -> bool:
    return importlib.util.find_spec(mod) is not None


class TestingEngine:
    """High-level entry point coordinating pytest execution + storage.

    Example::

        engine = TestingEngine()
        result = await engine.run(RunRequest(paths=["tests/"], parallel="auto"))
        await engine.store.save(result)
    """

    def __init__(
        self,
        *,
        runner: ParallelPytestRunner | None = None,
        store: ResultStore | None = None,
    ) -> None:
        self.runner = runner or ParallelPytestRunner()
        self.store = store or InMemoryResultStore()

    # -------------------------------------------------------- capabilities
    def capabilities(self) -> EngineCapabilities:
        return EngineCapabilities(
            pytest=_has("pytest"),
            xdist=_has("xdist"),
            asyncio=_has("pytest_asyncio"),
            hypothesis=_has("hypothesis"),
            factory_boy=_has("factory"),
            faker=_has("faker"),
            responses=_has("responses"),
            json_report=_has("pytest_jsonreport"),
            coverage=_has("pytest_cov"),
        )

    # ---------------------------------------------------------------- run
    async def run(self, request: RunRequest, *, persist: bool = True) -> RunResult:
        result = await self.runner.run(request)
        if persist:
            await self.store.save(result)
        return result

    async def run_many(
        self,
        requests: Iterable[RunRequest],
        *,
        concurrency: int = 2,
        persist: bool = True,
    ) -> list[RunResult]:
        """Run multiple pytest invocations concurrently (in addition to
        per-invocation `pytest-xdist` parallelism).
        """
        sem = asyncio.Semaphore(concurrency)

        async def _one(req: RunRequest) -> RunResult:
            async with sem:
                return await self.run(req, persist=persist)

        return await asyncio.gather(*(_one(r) for r in requests))
