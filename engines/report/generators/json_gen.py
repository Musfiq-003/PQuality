"""JSON report renderer."""
from __future__ import annotations

import json

from engines.report.models import Report


def render_json(report: Report, *, indent: int = 2) -> str:
    return json.dumps(
        report.model_dump(mode="json", exclude={"artifacts"}),
        indent=indent,
        default=str,
    )
