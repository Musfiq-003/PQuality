"""`StaticAnalysisEngine` — orchestrates all analyzers."""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timezone

from engines.static_analysis._common import iter_python_files, parse
from engines.static_analysis.analyzers.complexity import ComplexityAnalyzer
from engines.static_analysis.analyzers.dead_code import DeadCodeAnalyzer
from engines.static_analysis.analyzers.imports import UnusedImportsAnalyzer
from engines.static_analysis.analyzers.maintainability import MaintainabilityAnalyzer
from engines.static_analysis.analyzers.smells import CodeSmellAnalyzer
from engines.static_analysis.models import (
    AnalysisReport,
    AnalysisRequest,
    FileReport,
    Finding,
)
from engines.static_analysis.reporter import Reporter


class StaticAnalysisEngine:
    def __init__(
        self,
        *,
        complexity: ComplexityAnalyzer | None = None,
        dead_code: DeadCodeAnalyzer | None = None,
        imports: UnusedImportsAnalyzer | None = None,
        smells: CodeSmellAnalyzer | None = None,
        maintainability: MaintainabilityAnalyzer | None = None,
        reporter: Reporter | None = None,
    ) -> None:
        self.complexity = complexity or ComplexityAnalyzer()
        self.dead_code = dead_code or DeadCodeAnalyzer()
        self.imports = imports or UnusedImportsAnalyzer()
        self.smells = smells or CodeSmellAnalyzer()
        self.maintainability = maintainability or MaintainabilityAnalyzer()
        self.reporter = reporter or Reporter()

    def analyze(
        self, request: AnalysisRequest, *, format: str = "markdown",
    ) -> AnalysisReport:
        started = datetime.now(timezone.utc)
        file_reports: list[FileReport] = []
        all_findings: list[Finding] = []

        for path in iter_python_files(request.paths, request.exclude):
            parsed = parse(path)
            if not parsed:
                continue
            src, tree = parsed
            spath = str(path)

            metrics, cx_find = self.complexity.analyze(spath, tree, request)
            dc_find = self.dead_code.analyze(spath, tree)
            imp_find = self.imports.analyze(spath, tree)
            smell_find = self.smells.analyze(spath, tree, request)
            maint_metric, maint_find = self.maintainability.analyze(spath, src, tree)

            findings = cx_find + dc_find + imp_find + smell_find + maint_find
            file_reports.append(FileReport(
                file=spath, findings=findings,
                complexity=metrics, maintainability=maint_metric,
            ))
            all_findings.extend(findings)

        summary = dict(Counter(f.category for f in all_findings))
        report = AnalysisReport(
            run_id=uuid.uuid4().hex,
            started_at=started,
            finished_at=datetime.now(timezone.utc),
            files_analyzed=len(file_reports),
            files=file_reports,
            findings=all_findings,
            summary=summary,
            format=format,
            metadata={"paths": request.paths},
        )
        report.content = self.reporter.render(report, format=format)
        return report
