"""Structured, in-process logger for agents."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any


class AgentLogger:
    """Emits structured log records to Python `logging` and buffers them
    onto the current `AgentResult` for full-run traceability.
    """

    def __init__(self, agent_name: str, *, level: str = "INFO") -> None:
        self._log = logging.getLogger(f"agent.{agent_name}")
        self._log.setLevel(level)
        self.agent = agent_name
        self.records: list[dict[str, Any]] = []

    def _emit(self, level: str, message: str, **fields: Any) -> None:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "agent": self.agent,
            "level": level,
            "message": message,
            **fields,
        }
        self.records.append(record)
        self._log.log(getattr(logging, level, logging.INFO),
                      "%s %s", message, fields or "")

    def debug(self, message: str, **fields: Any) -> None:
        self._emit("DEBUG", message, **fields)

    def info(self, message: str, **fields: Any) -> None:
        self._emit("INFO", message, **fields)

    def warning(self, message: str, **fields: Any) -> None:
        self._emit("WARNING", message, **fields)

    def error(self, message: str, **fields: Any) -> None:
        self._emit("ERROR", message, **fields)

    def clear(self) -> None:
        self.records.clear()
