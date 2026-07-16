"""Chart rendering.

Renders `ChartSpec` to SVG (always available, zero-dependency) or PNG bytes
if matplotlib is installed. SVG is used inline in HTML/Markdown reports; PNG
bytes are used by the PDF generator.
"""
from __future__ import annotations

import math
from typing import Iterable

from engines.report.models import ChartSpec, ChartType

_PALETTE = ["#4f46e5", "#059669", "#dc2626", "#d97706", "#0891b2", "#7c3aed", "#db2777"]


def render_svg(chart: ChartSpec, *, width: int = 520, height: int = 260) -> str:
    """Zero-dependency SVG renderer for BAR / LINE / PIE."""
    if chart.type == ChartType.PIE:
        return _pie_svg(chart, width, height)
    if chart.type == ChartType.LINE:
        return _line_svg(chart, width, height)
    return _bar_svg(chart, width, height)


def render_png(chart: ChartSpec, *, width: int = 520, height: int = 260) -> bytes | None:
    """Optional matplotlib PNG. Returns None if matplotlib is not available."""
    try:  # pragma: no cover - optional dep
        import io

        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return None

    fig, ax = plt.subplots(figsize=(width / 100, height / 100), dpi=100)
    if chart.type == ChartType.PIE:
        ax.pie(chart.series, labels=chart.labels, colors=_PALETTE, autopct="%1.0f%%")
    elif chart.type == ChartType.LINE:
        ax.plot(chart.labels, chart.series, marker="o", color=_PALETTE[0])
        ax.grid(True, alpha=0.3)
    else:
        ax.bar(chart.labels, chart.series, color=_PALETTE[0])
        ax.grid(True, axis="y", alpha=0.3)
    ax.set_title(chart.title)
    if chart.unit:
        ax.set_ylabel(chart.unit)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()


# ---------- SVG helpers ----------

def _svg_wrap(width: int, height: int, body: str, title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{_esc(title)}" style="max-width:100%;height:auto;font-family:ui-sans-serif,system-ui,sans-serif">'
        f'<text x="12" y="18" font-size="13" font-weight="600" fill="#111827">{_esc(title)}</text>'
        f"{body}</svg>"
    )


def _bar_svg(chart: ChartSpec, w: int, h: int) -> str:
    left, right, top, bottom = 40, 12, 32, 28
    plot_w, plot_h = w - left - right, h - top - bottom
    values = list(chart.series) or [0]
    max_v = max(values + [1e-9])
    n = len(values)
    gap = 6
    bar_w = (plot_w - gap * (n - 1)) / max(n, 1)
    bars = []
    for i, v in enumerate(values):
        bh = (v / max_v) * plot_h if max_v else 0
        x = left + i * (bar_w + gap)
        y = top + (plot_h - bh)
        color = _PALETTE[i % len(_PALETTE)]
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" fill="{color}" rx="3"/>'
            f'<text x="{x + bar_w / 2:.1f}" y="{h - bottom + 14:.0f}" font-size="10" '
            f'text-anchor="middle" fill="#4b5563">{_esc(chart.labels[i] if i < len(chart.labels) else "")}</text>'
        )
    axis = (
        f'<line x1="{left}" y1="{top + plot_h}" x2="{w - right}" y2="{top + plot_h}" '
        f'stroke="#e5e7eb"/>'
    )
    return _svg_wrap(w, h, axis + "".join(bars), chart.title)


def _line_svg(chart: ChartSpec, w: int, h: int) -> str:
    left, right, top, bottom = 40, 12, 32, 28
    plot_w, plot_h = w - left - right, h - top - bottom
    values = list(chart.series)
    if not values:
        return _svg_wrap(w, h, "", chart.title)
    max_v, min_v = max(values), min(values)
    span = (max_v - min_v) or 1.0
    step = plot_w / max(len(values) - 1, 1)
    pts = [
        (left + i * step, top + plot_h - ((v - min_v) / span) * plot_h)
        for i, v in enumerate(values)
    ]
    path = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="{_PALETTE[0]}"/>' for x, y in pts
    )
    axis = (
        f'<line x1="{left}" y1="{top + plot_h}" x2="{w - right}" y2="{top + plot_h}" '
        f'stroke="#e5e7eb"/>'
    )
    return _svg_wrap(
        w, h, axis + f'<path d="{path}" fill="none" stroke="{_PALETTE[0]}" stroke-width="2"/>' + dots,
        chart.title,
    )


def _pie_svg(chart: ChartSpec, w: int, h: int) -> str:
    cx, cy, r = w / 2, h / 2 + 6, min(w, h) / 2 - 30
    total = sum(chart.series) or 1.0
    angle = -math.pi / 2
    slices = []
    legend = []
    for i, v in enumerate(chart.series):
        frac = v / total
        end = angle + frac * 2 * math.pi
        x1 = cx + r * math.cos(angle)
        y1 = cy + r * math.sin(angle)
        x2 = cx + r * math.cos(end)
        y2 = cy + r * math.sin(end)
        large = 1 if frac > 0.5 else 0
        color = _PALETTE[i % len(_PALETTE)]
        slices.append(
            f'<path d="M {cx:.1f},{cy:.1f} L {x1:.1f},{y1:.1f} '
            f'A {r:.1f},{r:.1f} 0 {large} 1 {x2:.1f},{y2:.1f} Z" fill="{color}"/>'
        )
        lbl = chart.labels[i] if i < len(chart.labels) else ""
        legend.append(
            f'<rect x="{w - 130}" y="{40 + i * 16}" width="10" height="10" fill="{color}"/>'
            f'<text x="{w - 114}" y="{49 + i * 16}" font-size="10" fill="#374151">'
            f'{_esc(lbl)} ({v:g})</text>'
        )
        angle = end
    return _svg_wrap(w, h, "".join(slices) + "".join(legend), chart.title)


def _esc(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_many_svg(charts: Iterable[ChartSpec]) -> list[str]:
    return [render_svg(c) for c in charts]
