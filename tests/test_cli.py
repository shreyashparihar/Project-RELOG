"""Tests for Relog CLI and foundation components."""

import tempfile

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


def test_scan_placeholder_with_valid_directory() -> None:
    """Test `relog scan` on a valid directory validates path and explains Phase 1 status."""
    with tempfile.TemporaryDirectory() as temp_dir:
        result = runner.invoke(app, ["scan", temp_dir])
        assert result.exit_code == 0
        assert "Phase 1 Skeleton Active" in result.output
        assert "Repository scanning is not implemented yet" in result.output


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

