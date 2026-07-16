"""`MutationEngine` — orchestrates generate → run → score → report."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

from engines.mutation.models import (
    MutantStatus,
    MutationReport,
    MutationRequest,
    MutationResult,
    MutationScore,
)
from engines.mutation.mutator import Mutator
from engines.mutation.recommender import suggest_improvements
from engines.mutation.reporter import Reporter
from engines.mutation.runner import MutantRunner
from engines.mutation.store import InMemoryMutationStore, MutationStore
from engines.testing.engine import TestingEngine


class MutationEngine:
    """High-level façade for mutation testing."""

    def __init__(
        self,
        *,
        testing_engine: TestingEngine | None = None,
        mutator: Mutator | None = None,
        runner: MutantRunner | None = None,
        reporter: Reporter | None = None,
        store: MutationStore | None = None,
    ) -> None:
        self.testing_engine = testing_engine or TestingEngine()
        self._mutator_override = mutator
        self.runner = runner or MutantRunner(self.testing_engine)
        self.reporter = reporter or Reporter()
        self.store = store or InMemoryMutationStore()

    # -------------------------------------------------------------- public
    async def run(
        self, request: MutationRequest, *,
        report_format: str = "markdown",
        persist: bool = True,
    ) -> MutationReport:
        started = datetime.now(timezone.utc)
        mutator = self._mutator_override or Mutator(
            operators=request.operators,
            exclude_lines=request.exclude_lines,
        )

        # Generate up-front so we can bound and schedule.
        generated: list[tuple] = []
        for i, pair in enumerate(mutator.generate(request.source_paths)):
            if request.max_mutants and i >= request.max_mutants:
                break
            generated.append(pair)

        results: list[MutationResult] = []
        if generated:
            sem = asyncio.Semaphore(max(1, request.concurrency))

            async def _run_one(mutant, mutated_src) -> MutationResult:
                async with sem:
                    return await self.runner.run(
                        mutant, mutated_src,
                        test_paths=request.test_paths,
                        cwd=request.cwd,
                        keyword=request.keyword,
                        markers=request.markers,
                        parallel=request.parallel,
                        timeout_s=request.per_test_timeout_s,
                        env=request.env,
                    )

            results = await asyncio.gather(
                *(_run_one(m, s) for m, s in generated)
            )

        score = self._score(results, generated_total=len(generated))
        suggestions = suggest_improvements(results, score)

        content = (
            self.reporter.json(results, score, suggestions)
            if report_format == "json"
            else self.reporter.markdown(results, score, suggestions)
        )
        report = MutationReport(
            run_id=uuid.uuid4().hex,
            format=report_format,
            content=content,
            score=score,
            results=results,
            started_at=started,
            finished_at=datetime.now(timezone.utc),
            metadata={
                "source_paths": request.source_paths,
                "test_paths": request.test_paths,
                "operators": [o.value for o in (request.operators or [])],
                "concurrency": request.concurrency,
            },
        )
        if persist:
            await self.store.save(report)
        return report

    # ------------------------------------------------------------- helpers
    @staticmethod
    def _score(results: list[MutationResult], *, generated_total: int) -> MutationScore:
        s = MutationScore(total=generated_total)
        for r in results:
            if r.status is MutantStatus.KILLED:
                s.killed += 1
            elif r.status is MutantStatus.SURVIVED:
                s.survived += 1
            elif r.status is MutantStatus.TIMEOUT:
                s.timeout += 1
            elif r.status is MutantStatus.ERROR:
                s.errors += 1
            elif r.status is MutantStatus.SKIPPED:
                s.skipped += 1
        return s
