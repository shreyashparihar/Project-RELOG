"""Tests for Phase 3 deterministic failure detectors."""

from pathlib import Path

from typer.testing import CliRunner

from relog.cli import app
from relog.detectors.failure_boundaries import FailureBoundariesDetector
from relog.detectors.registry import run_detectors
from relog.detectors.suppressed_exception import SuppressedExceptionDetector
from relog.detectors.vague_logging import VagueLoggingDetector
from relog.models import FindingStatus
from relog.parser.parser import parse_file

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "sample_repo"
runner = CliRunner()


def test_detector_swallowed_pass() -> None:
    """Exception swallowed with pass must be flagged as a confirmed local gap."""
    parsed = parse_file(FIXTURES_DIR / "swallowed_pass.py")
    detector = SuppressedExceptionDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    f = findings[0]
    assert f.status == FindingStatus.CONFIRMED_LOCAL_GAP
    assert f.category == "swallowed_exception"
    assert f.evidence.get("handler_action") == "pass"


def test_detector_swallowed_none() -> None:
    """Exception swallowed with return None must be flagged as a confirmed local gap."""
    parsed = parse_file(FIXTURES_DIR / "swallowed_none.py")
    detector = SuppressedExceptionDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    f = findings[0]
    assert f.status == FindingStatus.CONFIRMED_LOCAL_GAP
    assert f.category == "swallowed_exception"
    assert "None" in str(f.evidence.get("handler_action"))


def test_detector_logged_and_reraised() -> None:
    """Properly logged and re-raised exceptions must NOT be flagged as missing logs."""
    parsed = parse_file(FIXTURES_DIR / "logged_reraised.py")
    detector = SuppressedExceptionDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    f = findings[0]
    assert f.status == FindingStatus.ALREADY_INSTRUMENTED
    assert f.category == "instrumented_handler"


def test_detector_logged_with_logging_exception() -> None:
    """Exception logged with logging.exception must be marked already_instrumented."""
    parsed = parse_file(FIXTURES_DIR / "logged_logging_exception.py")
    detector = SuppressedExceptionDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    f = findings[0]
    assert f.status == FindingStatus.ALREADY_INSTRUMENTED


def test_detector_reraised_without_log() -> None:
    """Re-raised exception without local log must be needs_review, NOT confirmed gap."""
    parsed = parse_file(FIXTURES_DIR / "reraised_no_log.py")
    detector = SuppressedExceptionDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    f = findings[0]
    assert f.status == FindingStatus.NEEDS_REVIEW
    assert f.status != FindingStatus.CONFIRMED_LOCAL_GAP


def test_detector_vague_logging() -> None:
    """Handler logging generic message without exc_info must be flagged as needs_review."""
    parsed = parse_file(FIXTURES_DIR / "vague_log.py")
    detector = VagueLoggingDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    f = findings[0]
    assert f.status == FindingStatus.NEEDS_REVIEW
    assert f.category == "vague_error_log"
    assert f.evidence.get("message") == "error"


def test_detector_http_boundary() -> None:
    """Unwrapped HTTP boundary call must be marked informational."""
    parsed = parse_file(FIXTURES_DIR / "http_boundary.py")
    detector = FailureBoundariesDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    f = findings[0]
    assert f.status == FindingStatus.INFORMATIONAL
    assert f.category == "external_boundary"


def test_detector_db_boundary() -> None:
    """Unwrapped database commit boundary call must be marked informational."""
    parsed = parse_file(FIXTURES_DIR / "db_boundary.py")
    detector = FailureBoundariesDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    f = findings[0]
    assert f.status == FindingStatus.INFORMATIONAL
    assert f.category == "database_boundary"


def test_registry_stable_ids_and_determinism() -> None:
    """Registry assigns stable RL-XXX IDs and produces identical deterministic results."""
    files = [
        FIXTURES_DIR / "swallowed_pass.py",
        FIXTURES_DIR / "swallowed_none.py",
        FIXTURES_DIR / "http_boundary.py",
        FIXTURES_DIR / "syntax_invalid.py",
    ]
    modules = [parse_file(f, repository_root=FIXTURES_DIR) for f in files]

    findings_1 = run_detectors(modules)
    findings_2 = run_detectors(modules)

    assert len(findings_1) > 0
    assert len(findings_1) == len(findings_2)

    for idx, f in enumerate(findings_1, start=1):
        expected_id = f"RL-{idx:03d}"
        assert f.id == expected_id

    # Check determinism
    for f1, f2 in zip(findings_1, findings_2, strict=True):
        assert f1.id == f2.id
        assert f1.status == f2.status
        assert f1.category == f2.category


def test_cli_scan_with_findings_and_report(tmp_path: Path) -> None:
    """CLI scan against fixture folder outputs findings table and writes report."""
    report_file = tmp_path / "report.json"
    result = runner.invoke(app, ["scan", str(FIXTURES_DIR), "--report", str(report_file)])

    assert result.exit_code == 0
    assert "Audit Summary" in result.output
    assert "Diagnostic Findings" in result.output
    assert "RL-001" in result.output
    assert report_file.is_file()

    content = report_file.read_text(encoding="utf-8")
    assert "findings" in content
    assert "RL-001" in content

