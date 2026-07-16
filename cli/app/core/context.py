"""Shared CLI context: verbosity, output format, console, logger."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from rich.console import Console
from rich.logging import RichHandler


class OutputFormat(str, Enum):
    TEXT = "text"
    JSON = "json"


@dataclass
class CLIContext:
    verbose: int = 0
    quiet: bool = False
    output: OutputFormat = OutputFormat.TEXT
    no_color: bool = False
    console: Console = field(init=False)
    err_console: Console = field(init=False)

    def __post_init__(self) -> None:
        self.console = Console(no_color=self.no_color, quiet=self.quiet, soft_wrap=True)
        self.err_console = Console(stderr=True, no_color=self.no_color)
        self._configure_logging()

    def _configure_logging(self) -> None:
        level = logging.WARNING
        if self.verbose == 1:
            level = logging.INFO
        elif self.verbose >= 2:
            level = logging.DEBUG
        logging.basicConfig(
            level=level,
            format="%(message)s",
            datefmt="[%X]",
            handlers=[RichHandler(console=self.err_console, rich_tracebacks=True, show_path=False)],
            force=True,
        )

    @property
    def is_json(self) -> bool:
        return self.output is OutputFormat.JSON

    def emit(self, payload: Any, *, renderable: Any = None) -> None:
        """Emit a result: JSON if requested, otherwise the given renderable (or repr)."""
        if self.is_json:
            self.console.print_json(json.dumps(payload, default=str))
        elif renderable is not None:
            self.console.print(renderable)
        else:
            self.console.print(payload)

    def info(self, message: str) -> None:
        if self.is_json or self.quiet:
            return
        self.console.print(f"[cyan]{message}[/cyan]")

    def success(self, message: str) -> None:
        if self.is_json or self.quiet:
            return
        self.console.print(f"[bold green]{message}[/bold green]")

    def warn(self, message: str) -> None:
        if self.is_json:
            return
        self.err_console.print(f"[yellow]{message}[/yellow]")

    def error(self, message: str) -> None:
        if self.is_json:
            self.err_console.print_json(json.dumps({"error": message}))
        else:
            self.err_console.print(f"[bold red]error:[/bold red] {message}")
