"""Report Engine — unified quality reporting.

Aggregates data from Coverage, Security, Performance (and other) sources,
renders charts, and produces reports in HTML / Markdown / JSON / PDF with
an optional AI-generated executive summary.
"""
from engines.report.engine import ReportEngine
from engines.report.models import (
    ChartSpec,
    ChartType,
    CoverageData,
    PerformanceData,
    Report,
    ReportArtifact,
    ReportFormat,
    ReportRequest,
    ReportSection,
    SecurityData,
    SecurityFinding,
    Severity,
)
from engines.report.store import FileReportStore, InMemoryReportStore, ReportStore

__all__ = [
    "ReportEngine",
    "Report",
    "ReportArtifact",
    "ReportFormat",
    "ReportRequest",
    "ReportSection",
    "CoverageData",
    "SecurityData",
    "SecurityFinding",
    "Severity",
    "PerformanceData",
    "ChartSpec",
    "ChartType",
    "ReportStore",
    "InMemoryReportStore",
    "FileReportStore",
]
