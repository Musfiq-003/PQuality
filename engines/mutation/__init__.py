"""Mutation Testing Engine.

Generates source-level mutations (AST rewrites), executes the test suite
against each mutant via the `TestingEngine`, and computes a mutation
score with actionable recommendations.

Public surface:

* `MutationEngine` — orchestrator (generate → run → score → report).
* `Mutator` / `MUTATION_OPERATORS` — pluggable AST operators.
* `MutantRunner` — runs the test suite against a single mutant.
* `Reporter` — Markdown / JSON reports.
* `InMemoryMutationStore` / `FileMutationStore` — persistence.
"""
from __future__ import annotations

from engines.mutation.engine import MutationEngine
from engines.mutation.models import (
    Mutant,
    MutantStatus,
    MutationOperator,
    MutationReport,
    MutationRequest,
    MutationResult,
    MutationScore,
)
from engines.mutation.mutator import MUTATION_OPERATORS, Mutator
from engines.mutation.recommender import suggest_improvements
from engines.mutation.reporter import Reporter
from engines.mutation.runner import MutantRunner
from engines.mutation.store import (
    FileMutationStore,
    InMemoryMutationStore,
    MutationStore,
)

__all__ = [
    "FileMutationStore",
    "InMemoryMutationStore",
    "MUTATION_OPERATORS",
    "Mutant",
    "MutantRunner",
    "MutantStatus",
    "MutationEngine",
    "MutationOperator",
    "MutationReport",
    "MutationRequest",
    "MutationResult",
    "MutationScore",
    "MutationStore",
    "Mutator",
    "Reporter",
    "suggest_improvements",
]
