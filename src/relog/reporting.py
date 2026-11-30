"""Utilities for exporting scan reports as structured Markdown documents."""

from pathlib import Path

from relog.models import ScanReport


def save_markdown_report(report_md_text: str, output_path: Path) -> Path:
    """Safely save a Markdown audit report to disk without overwriting Python source files."""
    resolved_output = output_path.resolve()

    if resolved_output.suffix.lower() == ".py":
        raise ValueError(
            f"Safety check failed: output path '{output_path}' has a Python extension. "
            "Relog will not overwrite source code."
        )

    resolved_output.parent.mkdir(parents=True, exist_ok=True)
    resolved_output.write_text(report_md_text, encoding="utf-8")
    return resolved_output


def generate_markdown_scan_report(report: ScanReport) -> str:
    """Format a ScanReport into a comprehensive GitHub Flavored Markdown document."""
    s = report.summary
    md = [
        "# Relog Diagnostic Readiness Audit Report",
        "",
        f"- **Relog Version:** {report.relog_version}",
        f"- **Repository Root:** `{report.repository_root}`",
        f"- **Scan Timestamp:** {report.scan_timestamp.isoformat()}",
        f"- **LLM Stage Enabled:** {report.llm_enabled} ({report.llm_status.value})",
        "",
        "## Executive Summary",
        "",
        "| Metric | Count |",
        "| :--- | :--- |",
        f"| **Total Files Discovered** | {s.total_files_discovered} |",
        f"| **Files Scanned** | {s.total_files_scanned} |",
        f"| **Files Skipped** | {s.total_files_skipped} |",
        f"| **Parse Failures** | {s.total_parse_failures} |",
        f"| **Total Findings** | {len(report.findings)} |",
        "",
        "### Findings Breakdown by Status",
        "",
        "| Status | Count |",
        "| :--- | :--- |",
    ]

    for status_name, count in s.findings_by_status.items():
        md.append(f"| `{status_name}` | {count} |")

    md.extend([
        "",
        "## Diagnostic Findings",
        "",
        "| ID | Status | Severity | Location | Category | Explanation |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])

    for f in report.findings:
        loc = f"{f.file}:{f.line_start}"
        md.append(
            f"| `{f.id}` | `{f.status.value}` | `{f.severity.value}` | `{loc}` | `{f.category}` | {f.explanation} |"
        )

    md.extend(["", "## Detailed Finding Records", ""])

    for f in report.findings:
        md.append(f"### Finding `{f.id}`: {f.category} (`{f.file}:{f.line_start}`)")
        md.append("")
        md.append(f"- **Severity:** {f.severity.value}")
        md.append(f"- **Status:** {f.status.value}")
        md.append(f"- **Confidence:** {f.confidence * 100:.0f}%")
        if f.function:
            md.append(f"- **Enclosing Function:** `{f.function}`")
        md.append(f"- **Explanation:** {f.explanation}")
        md.append(f"- **Recommendation:** {f.recommendation}")
        if f.evidence:
            md.append(f"- **AST Evidence:** `{f.evidence}`")
        if f.limitations:
            md.append(f"- **Limitations:** {', '.join(f.limitations)}")
        if f.llm_assessment:
            md.append("- **LLM Review:**")
            md.append(f"  - Verdict: `{f.llm_assessment.get('assessment')}`")
            md.append(f"  - Rationale: {f.llm_assessment.get('rationale')}")
            md.append(f"  - Recommendation: {f.llm_assessment.get('recommendation')}")
        md.append("")

    if report.scan_limitations:
        md.extend(["## Analysis Limitations", ""])
        for lim in report.scan_limitations:
            md.append(f"- {lim}")
        md.append("")

    return "\n".join(md) + "\n"
