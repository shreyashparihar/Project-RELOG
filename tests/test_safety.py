"""Unit and integration tests for Phase 7 validation, security, and containment boundaries."""

import tempfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from relog.cli import app
from relog.models import Finding, FindingStatus, Severity
from relog.patch.planner import PatchPlanner
from relog.safety.containment import (
    PathSecurityError,
    atomic_write_file,
    verify_path_containment,
)
from relog.safety.models import CheckResult, CheckStatus, ValidationReport
from relog.safety.ruff import run_ruff_check
from relog.safety.runner import SafeTestRunner
from relog.safety.secrets import (
    inspect_source_for_sensitive_logging,
)

runner = CliRunner()


def test_path_containment_valid_file() -> None:
    """Target path resolving inside repo root is allowed."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_root = Path(tmp_dir)
        sub_file = repo_root / "subdir" / "code.py"
        sub_file.parent.mkdir(parents=True)
        sub_file.write_text("pass\n", encoding="utf-8")

        resolved = verify_path_containment(repo_root, Path("subdir/code.py"))
        assert resolved == sub_file.resolve()


def test_path_containment_outside_repo() -> None:
    """Target path resolving outside repo root raises PathSecurityError."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_root = Path(tmp_dir)
        escaped_path = Path("../outside.py")

        with pytest.raises(PathSecurityError, match="Path containment violation"):
            verify_path_containment(repo_root, escaped_path)


def test_path_containment_symlink() -> None:
    """Target path that is a symlink raises PathSecurityError."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_root = Path(tmp_dir)
        real_file = repo_root / "real.py"
        real_file.write_text("x = 1\n", encoding="utf-8")
        symlink_file = repo_root / "symlink.py"

        try:
            symlink_file.symlink_to(real_file)
        except (OSError, NotImplementedError):
            pytest.skip("Symlink creation not supported in this environment.")

        with pytest.raises(PathSecurityError, match="Symlink traversal violation"):
            verify_path_containment(repo_root, Path("symlink.py"))


def test_atomic_write_file_preserves_content() -> None:
    """atomic_write_file writes complete content atomically."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        target_path = Path(tmp_dir) / "output.txt"
        target_path.write_text("initial\n", encoding="utf-8")

        atomic_write_file(target_path, "updated content\n")
        assert target_path.read_text(encoding="utf-8") == "updated content\n"


def test_secret_inspection_safe_static_messages() -> None:
    """Safe static event messages are permitted."""
    safe_code = (
        'logger.exception("operation.failed")\n'
        'logger.error("database.query.timeout")\n'
    )
    is_safe, reason = inspect_source_for_sensitive_logging(safe_code)
    assert is_safe is True
    assert reason is None


def test_secret_inspection_rejects_credential_literals() -> None:
    """Log statements containing raw credential literals are flagged."""
    code_with_sk = 'logger.error("Failed with sk-abcdef12345678901234567890")\n'
    is_safe, reason = inspect_source_for_sensitive_logging(code_with_sk)
    assert is_safe is False
    assert "credential literal" in (reason or "")

    code_with_bearer = 'logger.error("Header: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9")\n'
    is_safe_b, reason_b = inspect_source_for_sensitive_logging(code_with_bearer)
    assert is_safe_b is False
    assert "credential literal" in (reason_b or "")


def test_secret_inspection_rejects_sensitive_f_strings() -> None:
    """F-strings interpolating passwords, tokens, or auth variables are flagged."""
    suspicious_snippets = [
        'logger.error(f"Login failed for password {user_password}")',
        'logger.exception(f"Invalid auth token {token}")',
        'logger.warning(f"Session {session_id} expired")',
        'logger.error(f"Failed with key {api_key}")',
    ]
    for snippet in suspicious_snippets:
        is_safe, reason = inspect_source_for_sensitive_logging(snippet)
        assert is_safe is False, f"Expected {snippet} to be flagged as unsafe"
        assert "sensitive" in (reason or "")


def test_secret_inspection_rejects_request_body_and_reflection() -> None:
    """F-strings and args logging request body or reflection dumps are flagged."""
    bad_snippets = [
        'logger.error(f"Payload: {request.body}")',
        'logger.error(f"User state: {vars(user)}")',
        'logger.error(f"User dict: {user.__dict__}")',
        'logger.error(request.body)',
    ]
    for snippet in bad_snippets:
        is_safe, reason = inspect_source_for_sensitive_logging(snippet)
        assert is_safe is False, f"Expected {snippet} to be flagged as unsafe"


def test_ruff_check_clean_file() -> None:
    """run_ruff_check passes on valid and clean Python file."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        code_file = Path(tmp_dir) / "clean.py"
        code_file.write_text("def hello() -> str:\n    return 'world'\n", encoding="utf-8")

        result = run_ruff_check(code_file)
        assert result.status in {CheckStatus.PASSED, CheckStatus.SKIPPED}


def test_validation_report_honesty_disclaimer() -> None:
    """Validation report explicitly contains honesty disclaimer about verification limits."""
    report = ValidationReport(
        checks=[
            CheckResult(name="ast_syntax", status=CheckStatus.PASSED, message="AST verified"),
        ]
    )
    assert "does not prove runtime correctness" in report.disclaimer


def test_patch_planner_attaches_structured_validation_report() -> None:
    """Patch planner attaches complete ValidationReport to generated PatchPlan."""
    source = (
        "import logging\n"
        "logger = logging.getLogger(__name__)\n\n"
        "def run():\n"
        "    try:\n"
        "        action()\n"
        "    except RuntimeError:\n"
        "        pass\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "app.py"
        target_file.write_text(source, encoding="utf-8")

        finding = Finding(
            id="RL-TEST-GAP",
            file="app.py",
            line_start=7,
            function="run",
            category="swallowed_exception",
            severity=Severity.HIGH,
            status=FindingStatus.CONFIRMED_LOCAL_GAP,
            confidence=0.9,
            evidence={"handler_action": "pass"},
            explanation="Swallowed with pass",
            recommendation="Log error",
        )

        planner = PatchPlanner()
        plan = planner.plan_patch(finding, repo_path=repo_path)

        assert plan.status.value == "planned"
        assert plan.validation_report is not None
        check_names = {c.name for c in plan.validation_report.checks}
        assert "path_containment" in check_names
        assert "ast_and_cst_syntax" in check_names
        assert "control_flow_invariance" in check_names
        assert "sensitive_data_and_secrets" in check_names


def test_safe_test_runner_refuses_unconfirmed_execution() -> None:
    """SafeTestRunner skips test execution when not explicitly confirmed."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        res = SafeTestRunner.run_isolated_tests(Path(tmp_dir), confirmed_untrusted=False)
        assert res.status == CheckStatus.SKIPPED
        assert "untrusted code" in res.message


def test_safe_test_runner_handles_docker_absence(monkeypatch: pytest.MonkeyPatch) -> None:
    """SafeTestRunner refuses host execution and skips when Docker is unavailable."""
    monkeypatch.setattr(SafeTestRunner, "is_docker_available", classmethod(lambda cls: False))
    with tempfile.TemporaryDirectory() as tmp_dir:
        res = SafeTestRunner.run_isolated_tests(Path(tmp_dir), confirmed_untrusted=True)
        assert res.status == CheckStatus.SKIPPED
        assert "Docker is not installed" in res.message


def test_cli_patch_displays_structured_validation_report() -> None:
    """CLI patch command outputs the structured validation checks."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        code_file = Path(tmp_dir) / "service.py"
        code_file.write_text(
            "def task():\n"
            "    try:\n"
            "        x = 1\n"
            "    except Exception:\n"
            "        pass\n",
            encoding="utf-8",
        )

        result = runner.invoke(app, ["patch", tmp_dir, "--finding", "RL-001", "--dry-run"])
        assert result.exit_code == 0
        assert "Structured Safety Validation Report" in result.output
        assert "path_containment" in result.output
        assert "ast_and_cst_syntax" in result.output
        assert "sensitive_data_and_secrets" in result.output


def test_cli_patch_with_run_tests_safety_notice() -> None:
    """CLI patch with --run-tests displays safety warning about untrusted code."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        code_file = Path(tmp_dir) / "service.py"
        code_file.write_text(
            "def task():\n"
            "    try:\n"
            "        x = 1\n"
            "    except Exception:\n"
            "        pass\n",
            encoding="utf-8",
        )

        result = runner.invoke(
            app,
            ["patch", tmp_dir, "--finding", "RL-001", "--apply", "-y", "--run-tests"],
        )
        assert result.exit_code == 0
        assert "Safety Notice" in result.output
        assert "untrusted code" in result.output.lower()
