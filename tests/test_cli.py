"""Tests for Relog CLI and foundation components."""

import json
import tempfile
from pathlib import Path

from typer.testing import CliRunner

import relog
from relog.cli import app
from relog.config import get_settings
from relog.models import Finding, FindingStatus, ScanReport, Severity

runner = CliRunner()


def test_package_version() -> None:
    """Verify that the package version is properly defined and exposed."""
    assert relog.__version__ == "0.1.0"


def test_cli_help() -> None:
    """Test `relog --help` produces helpful usage information and exits cleanly."""
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Relog" in result.output
    assert "scan" in result.output


def test_cli_version() -> None:
    """Test `relog --version` outputs the version number and exits cleanly."""
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "0.1.0" in result.output


def test_scan_help() -> None:
    """Test `relog scan --help` displays scan options."""
    result = runner.invoke(app, ["scan", "--help"])
    assert result.exit_code == 0
    assert "path" in result.output.lower()
    assert "--report" in result.output
    assert "--llm" in result.output


def test_scan_with_valid_directory() -> None:
    """Test `relog scan` on a valid directory executes repository inventory."""
    with tempfile.TemporaryDirectory() as temp_dir:
        result = runner.invoke(app, ["scan", temp_dir])
        assert result.exit_code == 0
        assert "Audit Summary" in result.output


def test_scan_placeholder_with_nonexistent_directory() -> None:
    """Test `relog scan` with a nonexistent path fails gracefully."""
    result = runner.invoke(app, ["scan", "this_path_does_not_exist_at_all_xyz_123"])
    assert result.exit_code != 0


def test_settings_initialization() -> None:
    """Test that application configuration loads with safe defaults."""
    settings = get_settings()
    assert settings.max_file_size_bytes > 0
    assert settings.max_files > 0
    assert settings.timeout_seconds > 0


def test_models_contracts() -> None:
    """Test core models can be instantiated and validated."""
    finding = Finding(
        id="RL-001",
        file="app/main.py",
        line_start=15,
        function="handle_request",
        category="swallowed_exception",
        severity=Severity.HIGH,
        status=FindingStatus.CONFIRMED_LOCAL_GAP,
        confidence=0.95,
        evidence={"handler_action": "pass"},
        explanation="Exception swallowed with pass and no logging.",
        recommendation="Log the exception with context or re-raise.",
        limitations=["Local file analysis only"],
    )
    assert finding.id == "RL-001"
    assert finding.status == FindingStatus.CONFIRMED_LOCAL_GAP

    report = ScanReport(
        relog_version="0.1.0",
        repository_root="app",
        findings=[finding],
    )
    assert report.relog_version == "0.1.0"
    assert len(report.findings) == 1


def test_scan_with_report_md_and_json(tmp_path: Path) -> None:
    """Test `relog scan` generates both JSON and Markdown reports."""
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    (repo_dir / "app.py").write_text("def test():\n    try:\n        pass\n    except Exception:\n        pass\n")

    json_report = tmp_path / "report.json"
    md_report = tmp_path / "report.md"

    result = runner.invoke(app, ["scan", str(repo_dir), "--report", str(json_report), "--report-md", str(md_report)])
    assert result.exit_code == 0
    assert json_report.exists()
    assert md_report.exists()

    md_content = md_report.read_text(encoding="utf-8")
    assert "Relog Diagnostic Readiness Audit Report" in md_content
    assert "RL-001" in md_content
    assert "Executive Summary" in md_content


def test_scan_format_json(tmp_path: Path) -> None:
    """Test `relog scan --format json` outputs valid JSON directly to stdout."""
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    (repo_dir / "app.py").write_text("def run():\n    pass\n")

    result = runner.invoke(app, ["scan", str(repo_dir), "--format", "json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["relog_version"] == relog.__version__
    assert "summary" in data


def test_show_command_full_and_finding(tmp_path: Path) -> None:
    """Test `relog show` displays summary table and individual finding details."""
    report_file = tmp_path / "report.json"
    finding = Finding(
        id="RL-001",
        file="app/main.py",
        line_start=15,
        function="handle_request",
        category="swallowed_exception",
        severity=Severity.HIGH,
        status=FindingStatus.CONFIRMED_LOCAL_GAP,
        confidence=0.95,
        evidence={"handler_action": "pass"},
        explanation="Exception swallowed with pass and no logging.",
        recommendation="Log the exception with context or re-raise.",
        limitations=["Local file analysis only"],
    )
    report = ScanReport(
        relog_version=relog.__version__,
        repository_root=str(tmp_path),
        findings=[finding],
    )
    report_file.write_text(report.model_dump_json(), encoding="utf-8")

    # 1. Full report show
    result_full = runner.invoke(app, ["show", str(report_file)])
    assert result_full.exit_code == 0
    assert "Audit Report Summary" in result_full.output
    assert "RL-001" in result_full.output

    # 2. Single finding show
    result_single = runner.invoke(app, ["show", str(report_file), "--finding", "RL-001"])
    assert result_single.exit_code == 0
    assert "Finding Details: RL-001" in result_single.output
    assert "swallowed_exception" in result_single.output
    assert "Automated Patch Available" in result_single.output

    # 3. Single finding JSON format
    result_json = runner.invoke(app, ["show", str(report_file), "--finding", "RL-001", "--format", "json"])
    assert result_json.exit_code == 0
    finding_data = json.loads(result_json.output)
    assert finding_data["id"] == "RL-001"

    # 4. Non-existent finding
    result_missing = runner.invoke(app, ["show", str(report_file), "--finding", "RL-999"])
    assert result_missing.exit_code != 0
    assert "Finding 'RL-999' was not found" in result_missing.output


def test_scan_sample_fastapi_app() -> None:
    """Test scanning the included sample_fastapi_app discovers all 4 intended cases."""
    sample_path = Path("examples/sample_fastapi_app")
    result = runner.invoke(app, ["scan", str(sample_path), "--format", "json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    findings = data["findings"]
    assert len(findings) == 4

    statuses = [f["status"] for f in findings]
    assert "confirmed_local_gap" in statuses
    assert "already_instrumented" in statuses
    assert "needs_review" in statuses
    assert "informational" in statuses

