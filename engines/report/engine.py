"""`ReportEngine` — orchestrates section assembly, AI summary, and rendering."""
from __future__ import annotations

import base64
import uuid

from engines.report.ai_summary import generate_summary
from engines.report.generators import render_html, render_json, render_markdown, render_pdf
from engines.report.generators.pdf import PdfBackendUnavailable
from engines.report.models import (
    Report,
    ReportArtifact,
    ReportFormat,
    ReportRequest,
    ReportSection,
)
from engines.report.sections import coverage_section, performance_section, security_section
from engines.report.store import InMemoryReportStore, ReportStore

_MIME = {
    ReportFormat.HTML: "text/html",
    ReportFormat.MARKDOWN: "text/markdown",
    ReportFormat.JSON: "application/json",
    ReportFormat.PDF: "application/pdf",
}


class ReportEngine:
    """High-level façade for report generation."""

    def __init__(self, *, store: ReportStore | None = None) -> None:
        self.store = store or InMemoryReportStore()

    async def generate(self, request: ReportRequest) -> Report:
        sections: list[ReportSection] = []
        if request.coverage:
            sections.append(coverage_section(request.coverage))
        if request.security:
            sections.append(security_section(request.security))
        if request.performance:
            sections.append(performance_section(request.performance))
        sections.extend(request.extra_sections)

        summary = await generate_summary(request)

        report = Report(
            id=str(uuid.uuid4()),
            project=request.project,
            title=request.title,
            summary_markdown=summary,
            sections=sections,
            metadata=dict(request.metadata),
        )

        for fmt in _dedupe(request.formats):
            artifact = self._render(report, fmt)
            if artifact:
                report.artifacts.append(artifact)

        await self.store.save(report)
        return report

    # ---------- rendering ----------

    def _render(self, report: Report, fmt: ReportFormat) -> ReportArtifact | None:
        base_name = f"{_slug(report.project)}-{report.id[:8]}"
        if fmt == ReportFormat.HTML:
            content = render_html(report)
            return ReportArtifact(
                format=fmt, filename=f"{base_name}.html", mime_type=_MIME[fmt],
                content=content, size_bytes=len(content.encode("utf-8")),
            )
        if fmt == ReportFormat.MARKDOWN:
            content = render_markdown(report)
            return ReportArtifact(
                format=fmt, filename=f"{base_name}.md", mime_type=_MIME[fmt],
                content=content, size_bytes=len(content.encode("utf-8")),
            )
        if fmt == ReportFormat.JSON:
            content = render_json(report)
            return ReportArtifact(
                format=fmt, filename=f"{base_name}.json", mime_type=_MIME[fmt],
                content=content, size_bytes=len(content.encode("utf-8")),
            )
        if fmt == ReportFormat.PDF:
            try:
                data = render_pdf(report)
            except PdfBackendUnavailable as exc:
                report.metadata.setdefault("warnings", []).append(str(exc))
                return None
            return ReportArtifact(
                format=fmt, filename=f"{base_name}.pdf", mime_type=_MIME[fmt],
                content_b64=base64.b64encode(data).decode("ascii"), size_bytes=len(data),
            )
        return None


def _dedupe(items: list[ReportFormat]) -> list[ReportFormat]:
    seen: set[ReportFormat] = set()
    out: list[ReportFormat] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in text.lower()).strip("-") or "report"
