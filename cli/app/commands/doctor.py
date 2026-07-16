"""Diagnostic checks: Python version, backend reachability, plugins."""
from __future__ import annotations

import platform
import sys

import httpx
import typer
from rich.table import Table

from app.core.config import get_settings
from app.core.context import CLIContext
from app.core.plugins import discover_plugins

app = typer.Typer(help="Diagnostic checks")


def _check_python() -> tuple[bool, str]:
    ok = sys.version_info >= (3, 11)
    return ok, f"{platform.python_version()} ({'ok' if ok else 'needs >= 3.11'})"


def _check_backend(url: str, timeout: float) -> tuple[bool, str]:
    try:
        r = httpx.get(f"{url}/health", timeout=timeout)
        r.raise_for_status()
        return True, f"reachable ({r.status_code})"
    except Exception as e:  # noqa: BLE001
        return False, f"unreachable: {e}"


@app.callback(invoke_without_command=True)
def doctor(ctx: typer.Context) -> None:
    cli: CLIContext = ctx.obj
    settings = get_settings()

    checks: list[tuple[str, bool, str]] = []
    ok, msg = _check_python()
    checks.append(("python", ok, msg))
    ok, msg = _check_backend(settings.api_base_url, settings.request_timeout)
    checks.append(("backend", ok, msg))
    plugins = discover_plugins()
    checks.append(("plugins", True, f"{len(plugins)} discovered"))

    all_ok = all(c[1] for c in checks)

    if cli.is_json:
        cli.emit(
            {
                "ok": all_ok,
                "checks": [{"name": n, "ok": o, "detail": d} for n, o, d in checks],
            }
        )
    else:
        table = Table(title="qp doctor")
        table.add_column("Check", style="cyan")
        table.add_column("Status")
        table.add_column("Detail", style="dim")
        for name, ok, detail in checks:
            badge = "[green]OK[/green]" if ok else "[red]FAIL[/red]"
            table.add_row(name, badge, detail)
        cli.console.print(table)

    if not all_ok:
        raise typer.Exit(code=1)
