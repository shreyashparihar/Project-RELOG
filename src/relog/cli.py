"""Command-line interface for Relog."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from relog import __version__

app = typer.Typer(
    name="relog",
    help="Relog — Python-first diagnostic-readiness auditor and safe auto-instrumentation tool.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def version_callback(value: bool) -> None:
    """Print the version of Relog and exit."""
    if value:
        console.print(f"[bold cyan]Relog[/bold cyan] version [green]{__version__}[/green]")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            "-v",
            help="Show Relog version and exit.",
            callback=version_callback,
            is_eager=True,
        ),
    ] = None,
) -> None:
    """Relog CLI root callback."""
    return None


@app.command(name="scan")
def scan_command(
    path: Annotated[
        Path,
        typer.Argument(
            help="Path to the Python repository or project directory to audit.",
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            resolve_path=True,
        ),
    ],
    report: Annotated[
        Path | None,
        typer.Option(
            "--report",
            "-r",
            help="Path to save the JSON diagnostic report.",
        ),
    ] = None,
    llm: Annotated[
        bool,
        typer.Option(
            "--llm",
            help="Enable optional LLM diagnostic assessment (disabled by default).",
        ),
    ] = False,
    no_llm: Annotated[
        bool,
        typer.Option(
            "--no-llm/--with-llm",
            help="Run deterministic static scan without LLM calls (default).",
        ),
    ] = True,
) -> None:
    """Scan a Python repository for diagnostic-readiness and error-observability gaps."""
    # Validate target directory
    if not path.is_dir():
        console.print(f"[red]Error:[/red] Target path '{path}' is not a directory.")
        raise typer.Exit(code=1)

    console.print(f"[bold cyan]Relog[/bold cyan] v{__version__} - Diagnostic Readiness Auditor")
    console.print(f"[yellow]Target repository:[/yellow] {path}")
    console.print(
        "[bold yellow]Phase 1 Skeleton Active:[/bold yellow] "
        "Repository scanning is not implemented yet. "
        "Safe repository discovery will be enabled in Phase 2."
    )


if __name__ == "__main__":
    app()
