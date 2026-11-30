"""Command-line interface for Relog."""

from collections import Counter
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from relog import __version__
from relog.benchmark import (
    BenchmarkEvaluator,
    format_markdown_report,
    print_console_benchmark_summary,
)
from relog.detectors.registry import run_detectors
from relog.intelligence import LLMEvaluator
from relog.models import FindingStatus, LLMStatus, ScanReport, ScanSummary
from relog.observability.analyzer import ObservabilityAnalyzer
from relog.parser.parser import parse_file
from relog.patch import PatchPlanner, PatchStatus, apply_patch
from relog.reporting import generate_markdown_scan_report, save_markdown_report
from relog.safety import CheckStatus, SafeTestRunner
from relog.scanner.scanner import scan_repository

app = typer.Typer(
    name="relog",
    help="Relog — Python-first diagnostic-readiness auditor and safe auto-instrumentation tool.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

STATUS_STYLES: dict[FindingStatus, str] = {
    FindingStatus.CONFIRMED_LOCAL_GAP: "bold red",
    FindingStatus.NEEDS_REVIEW: "bold yellow",
    FindingStatus.INFORMATIONAL: "cyan",
    FindingStatus.ALREADY_INSTRUMENTED: "green",
}


def version_callback(value: bool) -> None:
    """Print the version of Relog and exit."""
    if value:
        console.print(f"[bold cyan]Relog[/bold cyan] version [green]{__version__}[/green]")
        raise typer.Exit()


def save_scan_report(report: ScanReport, output_path: Path) -> Path:
    """Safely save a scan report to disk without overwriting Python source files."""
    resolved_output = output_path.resolve()

    if resolved_output.suffix.lower() == ".py":
        raise ValueError(
            f"Safety check failed: output path '{output_path}' has a Python extension. "
            "Relog will not overwrite source code."
        )

    resolved_output.parent.mkdir(parents=True, exist_ok=True)
    json_data = report.model_dump_json(indent=2)
    resolved_output.write_text(json_data, encoding="utf-8")
    return resolved_output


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
    report_md: Annotated[
        Path | None,
        typer.Option(
            "--report-md",
            help="Path to save the Markdown diagnostic audit report.",
        ),
    ] = None,
    llm: Annotated[
        bool,
        typer.Option(
            "--llm/--no-llm",
            help="Enable optional LLM diagnostic assessment (disabled by default).",
        ),
    ] = False,
    format: Annotated[
        str,
        typer.Option(
            "--format",
            help="Terminal output format: 'text' (default) or 'json'.",
        ),
    ] = "text",
) -> None:
    """Scan a Python repository for diagnostic-readiness and error-observability gaps."""
    if not path.is_dir():
        console.print(f"[red]Error:[/red] Target path '{path}' is not a directory.")
        raise typer.Exit(code=1)

    is_json = format.lower() == "json"

    if not is_json:
        console.print(f"[bold cyan]Relog[/bold cyan] v{__version__} - Diagnostic Readiness Auditor")
        console.print(f"[yellow]Scanning repository:[/yellow] {path}")

    # 1. Repository Inventory
    try:
        inventory = scan_repository(path)
    except Exception as err:
        if not is_json:
            console.print(f"[bold red]Scanner failure:[/bold red] {err}")
        raise typer.Exit(code=1) from err

    # 2. AST Parsing
    parsed_modules = []
    parse_failures = 0
    for scanned_file in inventory.scanned_files:
        full_file_path = path / scanned_file.path
        parsed = parse_file(full_file_path, repository_root=path)
        if parsed.parse_error:
            parse_failures += 1
        parsed_modules.append(parsed)

    # 3. Deterministic Detectors
    raw_findings = run_detectors(parsed_modules)

    # 4. Observability and Error-Propagation Analysis
    analyzer = ObservabilityAnalyzer()
    findings = analyzer.analyze(parsed_modules, raw_findings)

    # 5. Optional LLM Diagnostic Reasoning (Phase 5)
    llm_status = LLMStatus.NOT_REQUESTED
    scan_limitations = [
        "Deterministic local static AST analysis only.",
        "Cross-file and framework global handlers require manual review.",
    ]

    if llm:
        if not is_json:
            console.print(
                "[bold yellow]Privacy Notice:[/bold yellow] LLM reasoning enabled (--llm). "
                "Bounded, secret-redacted source snippets around candidate findings will be transmitted to the configured LLM provider."
            )
        evaluator = LLMEvaluator()
        if not evaluator.client.is_configured():
            if not is_json:
                console.print(
                    "[bold yellow]LLM Warning:[/bold yellow] --llm requested, but no API key is configured. "
                    "Set RELOG_LLM_API_KEY (or TRACEGUARD_LLM_API_KEY). Proceeding with static results only."
                )
            llm_status = LLMStatus.UNAVAILABLE
            scan_limitations.append("LLM assessment requested but provider API key is not configured.")
        else:
            if not is_json:
                console.print(
                    f"[cyan]Evaluating candidate findings with LLM ([bold]{evaluator.client.model}[/bold])...[/cyan]"
                )
            try:
                findings, llm_status = evaluator.evaluate_findings(findings, parsed_modules)
                if not is_json:
                    if llm_status == LLMStatus.COMPLETED:
                        console.print("[green]LLM diagnostic evaluation complete.[/green]")
                    elif llm_status == LLMStatus.PARTIAL:
                        console.print(
                            "[yellow]LLM diagnostic evaluation partially completed (some candidate findings failed or timed out).[/yellow]"
                        )
                    else:
                        console.print(
                            "[bold red]LLM diagnostic evaluation failed.[/bold red] Static findings preserved."
                        )
            except Exception as err:
                llm_status = LLMStatus.FAILED
                if not is_json:
                    console.print(
                        f"[bold red]LLM evaluation error:[/bold red] {err}. Static findings preserved."
                    )

    # Calculate Summaries
    status_counts = Counter(f.status.value for f in findings)
    severity_counts = Counter(f.severity.value for f in findings)

    summary = ScanSummary(
        total_files_discovered=inventory.total_discovered,
        total_files_scanned=inventory.total_scanned,
        total_files_skipped=inventory.total_skipped,
        total_parse_failures=parse_failures,
        findings_by_status=dict(status_counts),
        findings_by_severity=dict(severity_counts),
    )

    scan_report = ScanReport(
        relog_version=__version__,
        repository_root=inventory.repository_root,
        summary=summary,
        findings=findings,
        llm_enabled=llm,
        llm_status=llm_status,
        scan_limitations=scan_limitations,
    )

    # Output to stdout
    if is_json:
        typer.echo(scan_report.model_dump_json(indent=2))
    else:
        # Render Summary Panel
        summary_text = (
            f"[bold]Root:[/bold] {inventory.repository_root}\n"
            f"[bold]Files Scanned:[/bold] {inventory.total_scanned} "
            f"([yellow]{inventory.total_skipped} skipped[/yellow])\n"
            f"[bold]Parse Failures:[/bold] {parse_failures}\n"
            f"[bold]Total Findings:[/bold] {len(findings)}\n"
            f"  • [bold red]Confirmed Local Gaps:[/bold red] {status_counts.get(FindingStatus.CONFIRMED_LOCAL_GAP.value, 0)}\n"
            f"  • [bold yellow]Needs Review:[/bold yellow] {status_counts.get(FindingStatus.NEEDS_REVIEW.value, 0)}\n"
            f"  • [cyan]Informational:[/cyan] {status_counts.get(FindingStatus.INFORMATIONAL.value, 0)}\n"
            f"  • [green]Already Instrumented:[/green] {status_counts.get(FindingStatus.ALREADY_INSTRUMENTED.value, 0)}"
        )
        if llm:
            summary_text += f"\n[bold]LLM Reasoning Status:[/bold] {llm_status.value}"

        console.print(Panel(summary_text, title="Audit Summary", expand=False))

        # Render Findings Table
        if findings:
            table = Table(title="Diagnostic Findings", show_header=True)
            table.add_column("ID", style="bold cyan", no_wrap=True)
            table.add_column("Status", no_wrap=True)
            table.add_column("Severity", no_wrap=True)
            table.add_column("Location", style="blue", no_wrap=True)
            table.add_column("Category", style="magenta")
            table.add_column("Explanation")
            if llm:
                table.add_column("LLM Verdict", no_wrap=True)

            for f in findings:
                status_style = STATUS_STYLES.get(f.status, "white")
                status_display = f"[{status_style}]{f.status.value}[/{status_style}]"
                row_items = [
                    f.id,
                    status_display,
                    f.severity.value,
                    f"{f.file}:{f.line_start}",
                    f.category,
                    f.explanation,
                ]
                if llm:
                    if f.llm_assessment:
                        raw_verdict = f.llm_assessment.get("assessment", "unknown")
                        verdict_styles = {
                            "gap": "bold red",
                            "already_covered": "green",
                            "uncertain": "yellow",
                            "not_a_gap": "blue",
                        }
                        v_style = verdict_styles.get(raw_verdict, "white")
                        row_items.append(f"[{v_style}]{raw_verdict}[/{v_style}]")
                    else:
                        row_items.append("[dim]n/a[/dim]")
                table.add_row(*row_items)

            console.print(table)
        else:
            console.print("[green]No diagnostic gaps identified.[/green]")

    # 6. Save JSON Report if requested
    if report is not None:
        try:
            saved_path = save_scan_report(scan_report, report)
            if not is_json:
                console.print(f"[green]Full audit report saved to:[/green] {saved_path}")
        except Exception as err:
            console.print(f"[bold red]Failed to save report:[/bold red] {err}")
            raise typer.Exit(code=1) from err

    # 7. Save Markdown Report if requested
    if report_md is not None:
        try:
            md_content = generate_markdown_scan_report(scan_report)
            saved_md_path = save_markdown_report(md_content, report_md)
            if not is_json:
                console.print(f"[green]Markdown audit report saved to:[/green] {saved_md_path}")
        except Exception as err:
            console.print(f"[bold red]Failed to save markdown report:[/bold red] {err}")
            raise typer.Exit(code=1) from err


@app.command(name="show")
def show_command(
    report_path: Annotated[
        Path,
        typer.Argument(
            help="Path to the JSON scan report file to inspect.",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            resolve_path=True,
        ),
    ],
    finding: Annotated[
        str | None,
        typer.Option(
            "--finding",
            "-f",
            help="Specific finding ID to inspect in detail (e.g. RL-001).",
        ),
    ] = None,
    format: Annotated[
        str,
        typer.Option(
            "--format",
            help="Output format: 'text' (default) or 'json'.",
        ),
    ] = "text",
) -> None:
    """Inspect a saved diagnostic report or view details of a specific finding."""
    try:
        report_data = report_path.read_text(encoding="utf-8")
        scan_report = ScanReport.model_validate_json(report_data)
    except Exception as err:
        console.print(f"[bold red]Error loading report file '{report_path}':[/bold red] {err}")
        raise typer.Exit(code=1) from err

    is_json = format.lower() == "json"

    if finding:
        target_finding = next((f for f in scan_report.findings if f.id == finding), None)
        if target_finding is None:
            console.print(
                f"[bold red]Error:[/bold red] Finding '{finding}' was not found in report '{report_path}'."
            )
            raise typer.Exit(code=1)

        if is_json:
            typer.echo(target_finding.model_dump_json(indent=2))
            return

        status_style = STATUS_STYLES.get(target_finding.status, "white")
        detail_text = (
            f"[bold]Finding ID:[/bold] {target_finding.id}\n"
            f"[bold]Category:[/bold] {target_finding.category}\n"
            f"[bold]Status:[/bold] [{status_style}]{target_finding.status.value}[/{status_style}]\n"
            f"[bold]Severity:[/bold] {target_finding.severity.value}\n"
            f"[bold]Confidence:[/bold] {target_finding.confidence * 100:.0f}%\n"
            f"[bold]Location:[/bold] {target_finding.file}:{target_finding.line_start}"
        )
        if target_finding.line_end:
            detail_text += f"-{target_finding.line_end}"
        if target_finding.function:
            detail_text += f" (in `{target_finding.function}`)"

        detail_text += f"\n\n[bold]Explanation:[/bold]\n{target_finding.explanation}"
        detail_text += f"\n\n[bold]Recommendation:[/bold]\n{target_finding.recommendation}"

        if target_finding.evidence:
            detail_text += f"\n\n[bold]AST Evidence:[/bold]\n{target_finding.evidence}"

        if target_finding.limitations:
            detail_text += "\n\n[bold]Limitations:[/bold]\n" + "\n".join(
                f"• {lim}" for lim in target_finding.limitations
            )

        if target_finding.llm_assessment:
            verdict = target_finding.llm_assessment.get("assessment", "unknown")
            rationale = target_finding.llm_assessment.get("rationale", "")
            rec = target_finding.llm_assessment.get("recommendation", "")
            detail_text += (
                f"\n\n[bold]LLM Diagnostic Assessment:[/bold]\n"
                f"• Verdict: {verdict}\n"
                f"• Rationale: {rationale}\n"
                f"• Recommendation: {rec}"
            )

        if target_finding.status == FindingStatus.CONFIRMED_LOCAL_GAP:
            detail_text += (
                f"\n\n[bold green]Automated Patch Available:[/bold green] Run "
                f"`relog patch {scan_report.repository_root} --finding {target_finding.id} --dry-run` to preview patch."
            )
        else:
            detail_text += (
                f"\n\n[bold yellow]Automated Patch Refused:[/bold yellow] Status is "
                f"'{target_finding.status.value}'. Manual inspection recommended."
            )

        console.print(
            Panel(
                detail_text,
                title=f"Finding Details: {target_finding.id}",
                border_style="cyan",
                expand=False,
            )
        )
        return

    # No specific finding requested
    if is_json:
        typer.echo(scan_report.model_dump_json(indent=2))
        return

    s = scan_report.summary
    summary_text = (
        f"[bold]Report Version:[/bold] {scan_report.relog_version}\n"
        f"[bold]Repository Root:[/bold] {scan_report.repository_root}\n"
        f"[bold]Scan Timestamp:[/bold] {scan_report.scan_timestamp.isoformat()}\n"
        f"[bold]Files Scanned:[/bold] {s.total_files_scanned} "
        f"([yellow]{s.total_files_skipped} skipped[/yellow])\n"
        f"[bold]Parse Failures:[/bold] {s.total_parse_failures}\n"
        f"[bold]Total Findings:[/bold] {len(scan_report.findings)}\n"
        f"  • [bold red]Confirmed Local Gaps:[/bold red] {s.findings_by_status.get(FindingStatus.CONFIRMED_LOCAL_GAP.value, 0)}\n"
        f"  • [bold yellow]Needs Review:[/bold yellow] {s.findings_by_status.get(FindingStatus.NEEDS_REVIEW.value, 0)}\n"
        f"  • [cyan]Informational:[/cyan] {s.findings_by_status.get(FindingStatus.INFORMATIONAL.value, 0)}\n"
        f"  • [green]Already Instrumented:[/green] {s.findings_by_status.get(FindingStatus.ALREADY_INSTRUMENTED.value, 0)}"
    )
    if scan_report.llm_enabled:
        summary_text += f"\n[bold]LLM Reasoning Status:[/bold] {scan_report.llm_status.value}"

    console.print(Panel(summary_text, title="Audit Report Summary", expand=False))

    if scan_report.findings:
        table = Table(title=f"Findings in {report_path.name}", show_header=True)
        table.add_column("ID", style="bold cyan", no_wrap=True)
        table.add_column("Status", no_wrap=True)
        table.add_column("Severity", no_wrap=True)
        table.add_column("Location", style="blue", no_wrap=True)
        table.add_column("Category", style="magenta")
        table.add_column("Explanation")
        if scan_report.llm_enabled:
            table.add_column("LLM Verdict", no_wrap=True)

        for f in scan_report.findings:
            status_style = STATUS_STYLES.get(f.status, "white")
            status_display = f"[{status_style}]{f.status.value}[/{status_style}]"
            row_items = [
                f.id,
                status_display,
                f.severity.value,
                f"{f.file}:{f.line_start}",
                f.category,
                f.explanation,
            ]
            if scan_report.llm_enabled:
                if f.llm_assessment:
                    raw_verdict = f.llm_assessment.get("assessment", "unknown")
                    row_items.append(raw_verdict)
                else:
                    row_items.append("[dim]n/a[/dim]")
            table.add_row(*row_items)

        console.print(table)
        console.print(
            "\n[dim]To inspect a specific finding, run:[/dim] "
            f"[bold cyan]relog show {report_path} --finding <ID>[/bold cyan]"
        )
    else:
        console.print("[green]No diagnostic gaps identified in this report.[/green]")


@app.command(name="patch")
def patch_command(
    path: Annotated[
        Path,
        typer.Argument(
            help="Path to the repository or project directory.",
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            resolve_path=True,
        ),
    ],
    finding: Annotated[
        str,
        typer.Option(
            "--finding",
            "-f",
            help="Finding ID to generate an instrumentation patch for (e.g. RL-001).",
        ),
    ],
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Preview patch diff without applying changes (default behavior).",
        ),
    ] = False,
    apply: Annotated[
        bool,
        typer.Option(
            "--apply",
            help="Apply the generated patch to disk.",
        ),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help="Confirm application without interactive prompt.",
        ),
    ] = False,
    run_tests: Annotated[
        bool,
        typer.Option(
            "--run-tests",
            help="Run repository test suite in isolated container after patching (opt-in only).",
        ),
    ] = False,
    confirm_untrusted_tests: Annotated[
        bool,
        typer.Option(
            "--confirm-untrusted-tests",
            help="Explicitly acknowledge and confirm execution of untrusted repository test code.",
        ),
    ] = False,
) -> None:
    """Generate and safely apply reviewable instrumentation patches using LibCST."""
    console.print(f"[bold cyan]Relog[/bold cyan] v{__version__} - Safe Patch Generator")

    # Run read-only scan to locate finding
    try:
        inventory = scan_repository(path)
    except Exception as err:
        console.print(f"[bold red]Scan failure:[/bold red] {err}")
        raise typer.Exit(code=1) from err

    parsed_modules = []
    for scanned_file in inventory.scanned_files:
        full_file_path = path / scanned_file.path
        parsed = parse_file(full_file_path, repository_root=path)
        parsed_modules.append(parsed)

    raw_findings = run_detectors(parsed_modules)
    analyzer = ObservabilityAnalyzer()
    findings = analyzer.analyze(parsed_modules, raw_findings)

    target_finding = next((f for f in findings if f.id == finding), None)
    if target_finding is None:
        console.print(f"[bold red]Error:[/bold red] Finding '{finding}' was not found in '{path}'.")
        raise typer.Exit(code=1)

    # Plan patch
    planner = PatchPlanner()
    plan = planner.plan_patch(target_finding, repo_path=path)

    # Display structured validation checks if available
    if plan.validation_report:
        console.print("\n[bold]Structured Safety Validation Report:[/bold]")
        for check in plan.validation_report.checks:
            if check.status == CheckStatus.PASSED:
                icon = "[bold green]✓[/bold green]"
            elif check.status == CheckStatus.FAILED:
                icon = "[bold red]✗[/bold red]"
            elif check.status == CheckStatus.SKIPPED:
                icon = "[yellow]⚠[/yellow]"
            else:
                icon = "[dim]•[/dim]"
            console.print(f"  {icon} [bold]{check.name}[/bold]: {check.message}")
        console.print(f"[dim]{plan.validation_report.disclaimer}[/dim]\n")

    if plan.status == PatchStatus.REFUSED:
        console.print(f"[bold yellow]Patch Refused:[/bold yellow] {plan.refusal_reason}")
        if plan.manual_recommendation:
            console.print(f"[cyan]Manual Recommendation:[/cyan] {plan.manual_recommendation}")
        raise typer.Exit(code=0)

    # Display unified diff
    console.print(f"[bold]Proposed Patch for Finding [cyan]{plan.finding_id}[/cyan]:[/bold]")
    console.print(f"[dim]File:[/dim] {plan.target_file}:{plan.line_number}")
    if plan.logger_introduced:
        console.print("[dim]Note: Introducing standard library module-level logger declaration.[/dim]")

    diff_syntax = Syntax(plan.diff, "diff", theme="ansi_dark", background_color="default")
    console.print(Panel(diff_syntax, title=f"Unified Diff ({plan.target_file})", expand=False))

    should_apply = apply and not dry_run

    if not should_apply:
        console.print("[dim]Dry-run mode. To apply this patch, re-run with --apply.[/dim]")
        return

    # User confirmation required unless -y / --yes
    if not yes:
        confirmed = typer.confirm(f"Apply patch to '{plan.target_file}'?", default=False)
        if not confirmed:
            console.print("[yellow]Patch application cancelled by user.[/yellow]")
            return

    # Apply patch
    result = apply_patch(plan, repo_path=path)
    if result.status == PatchStatus.CONFLICT:
        console.print(f"[bold red]Patch Conflict:[/bold red] {result.refusal_reason}")
        raise typer.Exit(code=1)
    elif result.status == PatchStatus.APPLIED:
        console.print(f"[bold green]Patch successfully applied to:[/bold green] {result.target_file}")
    else:
        console.print(f"[bold red]Patch failed:[/bold red] {result.refusal_reason}")
        raise typer.Exit(code=1)

    # Optional test execution if explicitly requested
    if run_tests:
        console.print("\n[bold yellow]Safety Notice:[/bold yellow] Executing repository tests runs untrusted code.")
        test_result = SafeTestRunner.run_isolated_tests(
            path,
            confirmed_untrusted=confirm_untrusted_tests or yes,
        )
        if test_result.status == CheckStatus.PASSED:
            console.print(f"[bold green]Isolated Tests Passed:[/bold green] {test_result.message}")
        elif test_result.status == CheckStatus.SKIPPED:
            console.print(f"[yellow]Test Execution Skipped:[/yellow] {test_result.message}")
        else:
            console.print(f"[bold red]Isolated Tests Failed:[/bold red] {test_result.message}")


@app.command(name="benchmark")
def benchmark_command(
    corpus: Annotated[
        Path,
        typer.Option(
            "--corpus",
            "-c",
            help="Path to the directory containing benchmark scenarios.",
        ),
    ] = Path("benchmarks/corpus"),
    ground_truth: Annotated[
        Path,
        typer.Option(
            "--ground-truth",
            "-g",
            help="Path to the JSON ground truth file.",
        ),
    ] = Path("benchmarks/ground_truth.json"),
    output_json: Annotated[
        Path | None,
        typer.Option(
            "--output-json",
            help="Path to save detailed benchmark evaluation results as JSON.",
        ),
    ] = None,
    output_md: Annotated[
        Path | None,
        typer.Option(
            "--output-md",
            help="Path to save benchmark evaluation summary as Markdown.",
        ),
    ] = None,
    llm: Annotated[
        bool,
        typer.Option(
            "--llm",
            help="Evaluate with LLM-assisted hybrid analysis (requires API key).",
        ),
    ] = False,
) -> None:
    """Run labelled benchmark evaluation measuring detector accuracy and patch invariants."""
    console.print(f"[bold cyan]Relog[/bold cyan] v{__version__} - Labelled Benchmark Evaluator")

    if not ground_truth.is_file():
        console.print(f"[bold red]Error:[/bold red] Ground truth file not found at '{ground_truth}'.")
        raise typer.Exit(code=1)

    if not corpus.is_dir():
        console.print(f"[bold red]Error:[/bold red] Benchmark corpus directory not found at '{corpus}'.")
        raise typer.Exit(code=1)

    console.print(f"[dim]Corpus:[/dim] {corpus}")
    console.print(f"[dim]Ground Truth:[/dim] {ground_truth}")

    evaluator = BenchmarkEvaluator(ground_truth_file=ground_truth, corpus_dir=corpus)
    report = evaluator.run_evaluation(enable_llm=llm)

    print_console_benchmark_summary(report, console=console)

    if output_json is not None:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        console.print(f"[green]Saved JSON benchmark report to:[/green] {output_json}")

    if output_md is not None:
        output_md.parent.mkdir(parents=True, exist_ok=True)
        md_text = format_markdown_report(report)
        output_md.write_text(md_text, encoding="utf-8")
        console.print(f"[green]Saved Markdown benchmark report to:[/green] {output_md}")


@app.command(name="serve")
def serve_command(
    host: Annotated[
        str,
        typer.Option(
            "--host",
            "-h",
            help="Bind socket host address.",
        ),
    ] = "127.0.0.1",
    port: Annotated[
        int,
        typer.Option(
            "--port",
            "-p",
            help="Bind socket port number.",
        ),
    ] = 8000,
    workspace_root: Annotated[
        Path | None,
        typer.Option(
            "--workspace-root",
            "-w",
            help="Allowed workspace root directory for repository scans (defaults to current working directory).",
        ),
    ] = None,
) -> None:
    """Start the Relog FastAPI REST API service."""
    try:
        import uvicorn

        from relog.api.routes import set_scan_service
        from relog.api.service import ScanService
    except ImportError as err:
        console.print(
            "[bold red]API dependencies missing:[/bold red] "
            "Please install the API extra: [cyan]pip install relog[api][/cyan]"
        )
        raise typer.Exit(code=1) from err

    resolved_root = workspace_root.resolve() if workspace_root else Path.cwd().resolve()
    set_scan_service(ScanService(workspace_root=resolved_root))

    console.print(f"[bold cyan]Relog[/bold cyan] v{__version__} - API Service")
    console.print(f"[green]Starting server at:[/green] http://{host}:{port}")
    console.print(f"[dim]Workspace root restricted to:[/dim] {resolved_root}")
    console.print(f"[dim]API documentation available at:[/dim] http://{host}:{port}/docs")

    uvicorn.run("relog.api.app:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    app()
