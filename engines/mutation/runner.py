"""Runs the test suite against a single mutant."""
from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

from engines.mutation.models import (
    Mutant,
    MutantStatus,
    MutationResult,
)
from engines.testing.engine import TestingEngine
from engines.testing.models import RunRequest, TestOutcome


class MutantRunner:
    """Applies a mutant to a temporary workspace and runs pytest via
    the `TestingEngine`. Restores the file after the run."""

    def __init__(self, engine: TestingEngine | None = None) -> None:
        self.engine = engine or TestingEngine()

    async def run(
        self,
        mutant: Mutant,
        mutated_source: str,
        *,
        test_paths: list[str],
        cwd: str | None = None,
        keyword: str | None = None,
        markers: str | None = None,
        parallel: int | str | None = None,
        timeout_s: float = 60.0,
        env: dict[str, str] | None = None,
    ) -> MutationResult:
        target = Path(mutant.file)
        if not target.exists():
            return MutationResult(
                mutant=mutant, status=MutantStatus.ERROR,
                message=f"source file missing: {target}",
            )

        backup = Path(tempfile.mkstemp(prefix="mut-", suffix=".bak")[1])
        shutil.copy2(target, backup)
        started = time.perf_counter()
        try:
            target.write_text(mutated_source, encoding="utf-8")
            result = await self.engine.run(
                RunRequest(
                    paths=test_paths,
                    keyword=keyword,
                    markers=markers,
                    parallel=parallel,
                    cwd=cwd,
                    env=env or {},
                    timeout_s=timeout_s,
                    tags={"mutant": mutant.id, "operator": mutant.operator.value},
                ),
                persist=False,
            )
        except Exception as exc:  # pragma: no cover - defensive
            return MutationResult(
                mutant=mutant, status=MutantStatus.ERROR, message=repr(exc),
                duration_s=time.perf_counter() - started,
            )
        finally:
            shutil.copy2(backup, target)
            backup.unlink(missing_ok=True)

        duration = time.perf_counter() - started

        if result.exit_code == 124 or result.metadata.get("timeout"):
            return MutationResult(mutant=mutant, status=MutantStatus.TIMEOUT,
                                  duration_s=duration)
        if result.errors and not result.failures:
            return MutationResult(mutant=mutant, status=MutantStatus.ERROR,
                                  duration_s=duration,
                                  message=result.stderr[:500] or None)
        failing = [c.nodeid for c in result.failures
                   if c.outcome in (TestOutcome.FAILED, TestOutcome.ERROR)]
        if failing:
            return MutationResult(mutant=mutant, status=MutantStatus.KILLED,
                                  duration_s=duration, failing_tests=failing)
        return MutationResult(mutant=mutant, status=MutantStatus.SURVIVED,
                              duration_s=duration)
