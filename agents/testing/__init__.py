"""Testing Agent.

An `Agent` (from `agents.framework`) that can:

* Run `pytest` (parallel via `pytest-xdist` when installed).
* Generate unit tests from source using the Lovable AI Gateway.
* Analyze failures and produce structured diagnoses.
* Emit human + machine reports (Markdown + JSON).
* Persist runs to a pluggable `ResultStore`.
"""
from __future__ import annotations

from agents.testing.agent import TestingAgent, build_testing_agent
from agents.testing.analyzer import FailureAnalysis, FailureAnalyzer
from agents.testing.generator import TestGenerator
from agents.testing.llm import TestingLLMClient, build_default_gateway, build_testing_llm
from agents.testing.models import (
    FailureRecord,
    GeneratedTest,
    ReportFormat,
    TestingReport,
    TestingTask,
    TestingTaskKind,
    TestOutcome,
    TestRunResult,
)
from agents.testing.reporter import Reporter
from agents.testing.runner import PytestRunner
from agents.testing.store import FileResultStore, InMemoryResultStore, ResultStore

__all__ = [
    "FailureAnalysis",
    "FailureAnalyzer",
    "FailureRecord",
    "FileResultStore",
    "GeneratedTest",
    "InMemoryResultStore",
    "PytestRunner",
    "Reporter",
    "ReportFormat",
    "ResultStore",
    "TestingAgent",
    "TestingLLMClient",
    "TestingReport",
    "TestingTask",
    "TestingTaskKind",
    "TestGenerator",
    "TestOutcome",
    "TestRunResult",
    "build_default_gateway",
    "build_testing_agent",
    "build_testing_llm",
]

