"""Testing Engine.

A lightweight orchestration layer over the Python testing ecosystem:

* `pytest` — test executor.
* `pytest-xdist` — parallel execution (`-n N` / `-n auto`).
* `pytest-asyncio` — async test support.
* `Hypothesis` — property-based test helpers.
* `factory-boy` + `Faker` — fixture / data factories.
* `responses` — HTTP mocking for `requests`.

Exposes a `TestingEngine` façade that can:

* Discover tests.
* Run pytest in parallel and parse structured results.
* Persist results to a pluggable `ResultStore`.
* Expose reusable helpers (`hypothesis_settings`, `fake`, `BaseFactory`,
  `mocked_responses`, `async_test`) for consumer test suites.

The engine has NO hard dependency on any specific optional package at
import time — every integration is gated with an `importlib.util.find_spec`
check and a graceful fallback.
"""
from __future__ import annotations

from engines.testing.engine import TestingEngine
from engines.testing.helpers import (
    BaseFactory,
    async_test,
    fake,
    hypothesis_settings,
    mocked_responses,
)
from engines.testing.models import (
    EngineCapabilities,
    RunRequest,
    RunResult,
    TestCase,
    TestOutcome,
)
from engines.testing.runner import ParallelPytestRunner
from engines.testing.store import FileResultStore, InMemoryResultStore, ResultStore

__all__ = [
    "BaseFactory",
    "EngineCapabilities",
    "FileResultStore",
    "InMemoryResultStore",
    "ParallelPytestRunner",
    "ResultStore",
    "RunRequest",
    "RunResult",
    "TestCase",
    "TestOutcome",
    "TestingEngine",
    "async_test",
    "fake",
    "hypothesis_settings",
    "mocked_responses",
]
