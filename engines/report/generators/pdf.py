"""PDF report renderer.

Uses ReportLab when available. If ReportLab is not installed, raises
``PdfBackendUnavailable`` so callers can degrade gracefully.
"""
from __future__ import annotations

from engines.report.charts import render_png
from engines.report.models import Report, ReportSection


class PdfBackendUnavailable(RuntimeError):
    """Raised when no PDF backend (ReportLab) is installed."""


def render_pdf(report: Report) -> bytes:
    try:  # pragma: no cover - optional dep
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import LETTER
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            Image,
            PageBreak,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except Exception as exc:  # pragma: no cover
        raise PdfBackendUnavailable(
            "PDF generation requires 'reportlab'. Install it with `pip install reportlab`."
        ) from exc

    import io

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=LETTER, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch, title=report.title,
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Meta", parent=styles["Normal"], textColor=colors.grey, fontSize=9))

    story = [
        Paragraph(_esc(report.title), styles["Title"]),
        Paragraph(
            f"Project: <b>{_esc(report.project)}</b> — generated "
            f"{report.generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
            styles["Meta"],
        ),
        Spacer(1, 12),
    ]

    if report.summary_markdown:
        story.append(Paragraph("<b>Executive summary</b>", styles["Heading2"]))
        for line in report.summary_markdown.splitlines():
            if line.strip():
                story.append(Paragraph(_md_inline(line), styles["Normal"]))
        story.append(Spacer(1, 12))

    for section in report.sections:
        story.extend(_render_section_pdf(section, styles, Image, Paragraph, Spacer, Table, TableStyle, colors))
        story.append(Spacer(1, 12))

    doc.build(story)
    return buf.getvalue()


def _render_section_pdf(section: ReportSection, styles, Image, Paragraph, Spacer, Table, TableStyle, colors):  # type: ignore[no-untyped-def]
    import io

    out = [Paragraph(_esc(section.title), styles["Heading2"])]
    if section.metrics:
        rows = [["Metric", "Value"]] + [
            [k, f"{v:.2f}" if isinstance(v, float) else str(v)]
            for k, v in section.metrics.items()
        ]
        t = Table(rows, hAlign="LEFT", colWidths=[180, 200])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        out.append(t)
        out.append(Spacer(1, 8))

    for line in section.body_markdown.splitlines():
        if line.strip():
            out.append(Paragraph(_md_inline(line), styles["Normal"]))

    for chart in section.charts:
        png = render_png(chart)
        if png:
            out.append(Spacer(1, 6))
            out.append(Image(io.BytesIO(png), width=440, height=220))
    return out


def _esc(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _md_inline(line: str) -> str:
    import re

    text = _esc(line)
    text = re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"^\- ", "• ", text)
    return text
