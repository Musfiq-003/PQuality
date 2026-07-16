"""Data models for the Mutation Testing Engine."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


class MutantStatus(str, Enum):
    KILLED = "killed"           # tests failed → good
    SURVIVED = "survived"       # tests passed → bad
    TIMEOUT = "timeout"         # treated as killed by convention
    ERROR = "error"             # mutant did not compile / crashed
    SKIPPED = "skipped"         # excluded by config


class MutationOperator(str, Enum):
    ARITHMETIC = "arithmetic"        # + ↔ -, * ↔ /
    COMPARISON = "comparison"        # < ↔ >=, == ↔ !=
    BOOLEAN = "boolean"              # and ↔ or, not X → X
    CONSTANT = "constant"            # 0 ↔ 1, True ↔ False, "" ↔ "MUT"
    RETURN = "return"                # return X → return None
    UNARY = "unary"                  # -X → X


class Mutant(BaseModel):
    id: str
    file: str
    line: int
    col: int
    operator: MutationOperator
    original: str
    mutated: str
    description: str = ""


class MutationResult(BaseModel):
    mutant: Mutant
    status: MutantStatus
    duration_s: float = 0.0
    failing_tests: list[str] = Field(default_factory=list)
    message: str | None = None


class MutationScore(BaseModel):
    total: int = 0
    killed: int = 0
    survived: int = 0
    timeout: int = 0
    errors: int = 0
    skipped: int = 0

    @property
    def evaluated(self) -> int:
        return self.killed + self.survived + self.timeout

    @property
    def score(self) -> float:
        """Killed / (killed + survived + timeout). 0..1."""
        denom = self.evaluated
        if denom == 0:
            return 0.0
        return (self.killed + self.timeout) / denom


class MutationRequest(BaseModel):
    source_paths: list[str] = Field(..., description="Files or dirs to mutate")
    test_paths: list[str] = Field(default_factory=lambda: ["."])
    operators: list[MutationOperator] | None = None    # None = all
    max_mutants: int | None = None
    parallel: int | str | None = None                  # for pytest-xdist per run
    concurrency: int = 2                               # parallel mutant runs
    per_test_timeout_s: float = 60.0
    keyword: str | None = None
    markers: str | None = None
    cwd: str | None = None
    env: dict[str, str] = Field(default_factory=dict)
    exclude_lines: dict[str, list[int]] = Field(default_factory=dict)


class MutationReport(BaseModel):
    run_id: str
    format: str                                        # "markdown" | "json"
    content: str
    score: MutationScore
    results: list[MutationResult]
    started_at: datetime = Field(default_factory=_now)
    finished_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
