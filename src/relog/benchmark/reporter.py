"""Report generation utilities formatting benchmark metrics as Markdown and Rich CLI tables."""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from relog.benchmark.models import BenchmarkReport


def format_markdown_report(report: BenchmarkReport) -> str:
    """Format a BenchmarkReport into human-readable GitHub Flavored Markdown."""
    m = report.deterministic_gap_metrics
    p = report.patch_metrics

    md = [
        f"# Relog Benchmark Evaluation Report (v{report.benchmark_version})",
        "",
        f"- **Relog Version:** {report.relog_version}",
        f"- **Evaluated Timestamp:** {report.timestamp.isoformat()}",
        f"- **Total Scenarios Evaluated:** {report.total_scenarios}",
        f"- **LLM Stage Baseline:** {report.llm_evaluation_status}",
        "",
        "## 1. Confirmed Gap Detection Performance (Binary Metrics)",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| **True Positives (TP)** | {m.true_positives} |",
        f"| **False Positives (FP)** | {m.false_positives} |",
        f"| **True Negatives (TN)** | {m.true_negatives} |",
        f"| **False Negatives (FN)** | {m.false_negatives} |",
        f"| **Precision** | **{m.precision * 100:.1f}%** ({m.precision}) |",
        f"| **Recall** | **{m.recall * 100:.1f}%** ({m.recall}) |",
        f"| **F1-Score** | **{m.f1 * 100:.1f}%** ({m.f1}) |",
        "",
        "## 2. Automated Patch Generation & Invariant Metrics",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| **Supported Fixtures Eligible** | {p.total_patch_eligible} |",
        f"| **Patches Generated** | {p.patches_generated} |",
        f"| **Syntax Validated (LibCST & AST)** | {p.syntax_validation_passed} |",
        f"| **Safety Invariants Passed** | {p.invariants_validation_passed} |",
        f"| **Patch Success Rate** | **{p.patch_success_rate * 100:.1f}%** |",
        "",
        "## 3. Detailed Scenario Results",
        "",
        "| ID | Scenario File | Expected | Predicted | Match | Patch Invariants |",
        "| :--- | :--- | :--- | :--- | :---: | :---: |",
    ]

    for s in report.scenario_results:
        match_str = "PASS" if s.is_match else "FAIL"
        patch_str = "PASS" if s.patch_passed_invariants else ("N/A" if not s.patch_attempted else "FAIL")
        md.append(
            f"| `{s.scenario_id}` | `{s.file_name}` | `{s.expected_status}` | `{s.predicted_status}` | {match_str} | {patch_str} |"
        )

    md.extend([
        "",
        "## 4. Methodological Limitations",
        "",
        "- Detection metrics evaluate static AST and local error-propagation heuristics.",
        "- A failure to detect a gap does not imply production safety; global frameworks require separate review.",
        "- Patch metrics evaluate syntax and structural invariants, not runtime semantic correctness.",
    ])

    return "\n".join(md) + "\n"


def print_console_benchmark_summary(report: BenchmarkReport, console: Console) -> None:
    """Render a summary of benchmark results using Rich panels and tables."""
    m = report.deterministic_gap_metrics
    p = report.patch_metrics

    summary_text = (
        f"[bold]Total Scenarios:[/bold] {report.total_scenarios}\n"
        f"[bold]Gap Precision:[/bold] [green]{m.precision * 100:.1f}%[/green]  "
        f"[bold]Gap Recall:[/bold] [green]{m.recall * 100:.1f}%[/green]  "
        f"[bold]Gap F1:[/bold] [bold cyan]{m.f1 * 100:.1f}%[/bold cyan]\n"
        f"[bold]Confusion Matrix:[/bold] TP={m.true_positives}, FP={m.false_positives}, TN={m.true_negatives}, FN={m.false_negatives}\n"
        f"[bold]Patch Invariant Success Rate:[/bold] [bold green]{p.patch_success_rate * 100:.1f}%[/bold green] "
        f"({p.invariants_validation_passed}/{p.total_patch_eligible} eligible)"
    )
    console.print(Panel(summary_text, title="Relog Benchmark Evaluation Summary", expand=False))

    table = Table(title="Benchmark Scenarios Evaluation", show_header=True)
    table.add_column("ID", style="bold cyan", no_wrap=True)
    table.add_column("File", style="blue")
    table.add_column("Expected")
    table.add_column("Predicted")
    table.add_column("Match", no_wrap=True)
    table.add_column("Patch", no_wrap=True)

    for s in report.scenario_results:
        match_display = "[green]✓[/green]" if s.is_match else "[red]✗[/red]"
        patch_display = (
            "[green]✓[/green]"
            if s.patch_passed_invariants
            else ("[dim]n/a[/dim]" if not s.patch_attempted else "[red]✗[/red]")
        )
        table.add_row(
            s.scenario_id,
            s.file_name,
            s.expected_status,
            s.predicted_status,
            match_display,
            patch_display,
        )

    console.print(table)

