"""Unit and integration tests for Phase 6 LibCST safe patch generation."""

import tempfile
from pathlib import Path

from typer.testing import CliRunner

from relog.cli import app
from relog.models import Finding, FindingStatus, Severity
from relog.patch.applier import apply_patch
from relog.patch.models import PatchStatus
from relog.patch.planner import PatchPlanner
from relog.patch.validator import validate_patch

runner = CliRunner()


def make_finding(
    finding_id: str = "RL-TEST-001",
    file_rel: str = "module.py",
    line_start: int = 5,
    status: FindingStatus = FindingStatus.CONFIRMED_LOCAL_GAP,
    category: str = "swallowed_exception",
) -> Finding:
    """Helper to create a deterministic sample finding."""
    return Finding(
        id=finding_id,
        file=file_rel,
        line_start=line_start,
        line_end=line_start + 2,
        function="handle_task",
        category=category,
        severity=Severity.HIGH,
        status=status,
        confidence=0.9,
        evidence={"handler_action": "pass"},
        explanation="Exception swallowed with pass.",
        recommendation="Log the exception with context or re-raise.",
    )


def test_swallowed_exception_with_existing_logger() -> None:
    """When module already has `logger = logging.getLogger(...)`, patch uses existing logger."""
    source = (
        "import logging\n"
        "logger = logging.getLogger(__name__)\n\n"
        "def do_task():\n"
        "    try:\n"
        "        x = 1 / 0\n"
        "    except ZeroDivisionError:\n"
        "        pass\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "module.py"
        target_file.write_text(source, encoding="utf-8")

        finding = make_finding(line_start=7)
        planner = PatchPlanner()
        plan = planner.plan_patch(finding, repo_path=repo_path)

        assert plan.status == PatchStatus.PLANNED
        assert plan.is_applicable is True
        assert plan.logger_introduced is False
        assert '+        logger.exception("operation.failed")' in plan.diff
        # Verify no duplicate logger declaration was introduced
        assert plan.modified_content.count("logger = logging.getLogger") == 1


def test_swallowed_exception_with_no_logger() -> None:
    """When module has no logger, safe module-level logger declaration is introduced."""
    source = (
        "# Module docstring\n"
        "def compute():\n"
        "    try:\n"
        "        val = int('bad')\n"
        "    except ValueError:\n"
        "        return None\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "module.py"
        target_file.write_text(source, encoding="utf-8")

        finding = make_finding(line_start=5)
        planner = PatchPlanner()
        plan = planner.plan_patch(finding, repo_path=repo_path)

        assert plan.status == PatchStatus.PLANNED
        assert plan.is_applicable is True
        assert plan.logger_introduced is True
        assert "+import logging" in plan.diff
        assert "+logger = logging.getLogger(__name__)" in plan.diff
        assert '+        logger.exception("operation.failed")' in plan.diff


def test_existing_logger_in_handler_no_patch_generated() -> None:
    """If the target handler already contains logging calls, refuse generating a patch."""
    source = (
        "import logging\n"
        "logger = logging.getLogger(__name__)\n\n"
        "def run():\n"
        "    try:\n"
        "        risky()\n"
        "    except Exception:\n"
        "        logger.info('Already logged')\n"
        "        pass\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "module.py"
        target_file.write_text(source, encoding="utf-8")

        finding = make_finding(line_start=7)
        planner = PatchPlanner()
        plan = planner.plan_patch(finding, repo_path=repo_path)

        assert plan.status == PatchStatus.REFUSED
        assert plan.is_applicable is False
        assert "already contains recognized logging" in (plan.refusal_reason or "")


def test_name_collision_refuses_patch() -> None:
    """When identifier 'logger' is used for non-logging purpose, refuse automatic patch."""
    source = (
        'logger = "not_a_logging_instance"\n\n'
        "def calculate():\n"
        "    try:\n"
        "        1 / 0\n"
        "    except ZeroDivisionError:\n"
        "        pass\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "module.py"
        target_file.write_text(source, encoding="utf-8")

        finding = make_finding(line_start=5)
        planner = PatchPlanner()
        plan = planner.plan_patch(finding, repo_path=repo_path)

        assert plan.status == PatchStatus.REFUSED
        assert plan.is_applicable is False
        assert "name collision" in (plan.refusal_reason or "")


def test_unsupported_handler_or_status_returns_manual_recommendation() -> None:
    """Unsupported findings (e.g. NEEDS_REVIEW) receive manual recommendation only."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "module.py"
        target_file.write_text("pass\n", encoding="utf-8")

        # Case 1: Status is NEEDS_REVIEW
        finding_review = make_finding(status=FindingStatus.NEEDS_REVIEW)
        planner = PatchPlanner()
        plan_review = planner.plan_patch(finding_review, repo_path=repo_path)

        assert plan_review.status == PatchStatus.REFUSED
        assert "Only confirmed local gaps" in (plan_review.refusal_reason or "")
        assert plan_review.manual_recommendation == finding_review.recommendation

        # Case 2: Category is unsupported (e.g. unlogged_reraise)
        finding_category = make_finding(category="unlogged_reraise")
        finding_category.evidence = {"handler_action": "reraise"}
        plan_cat = planner.plan_patch(finding_category, repo_path=repo_path)

        assert plan_cat.status == PatchStatus.REFUSED
        assert "unsupported" in (plan_cat.refusal_reason or "")
        assert plan_cat.manual_recommendation == finding_category.recommendation


def test_source_hash_changed_refuses_applying_patch() -> None:
    """If file is modified after patch was planned, application is refused on conflict."""
    source = (
        "def work():\n"
        "    try:\n"
        "        x = 1\n"
        "    except Exception:\n"
        "        pass\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "module.py"
        target_file.write_text(source, encoding="utf-8")

        finding = make_finding(line_start=4)
        planner = PatchPlanner()
        plan = planner.plan_patch(finding, repo_path=repo_path)
        assert plan.is_applicable is True

        # Now simulate an external file edit on disk
        target_file.write_text(source + "\n# Extra edit made externally\n", encoding="utf-8")

        # Attempt to apply stale plan
        applied_plan = apply_patch(plan, repo_path=repo_path)
        assert applied_plan.status == PatchStatus.CONFLICT
        assert "Conflict detected" in (applied_plan.refusal_reason or "")


def test_comments_and_formatting_preserved() -> None:
    """LibCST preserves inline comments, trailing comments, and indentation."""
    source = (
        "# Top file header\n"
        "def complex_func(a: int) -> int:\n"
        "    # Step 1: try block\n"
        "    try:\n"
        "        res = 100 // a  # Inline division\n"
        "    except ZeroDivisionError:  # Target handler\n"
        "        # Handle zero division gracefully\n"
        "        return 0\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "module.py"
        target_file.write_text(source, encoding="utf-8")

        finding = make_finding(line_start=7)
        planner = PatchPlanner()
        plan = planner.plan_patch(finding, repo_path=repo_path)

        assert plan.status == PatchStatus.PLANNED
        modified = plan.modified_content

        assert "# Top file header" in modified
        assert "# Step 1: try block" in modified
        assert "# Inline division" in modified
        assert "# Handle zero division gracefully" in modified
        assert "logger.exception(" in modified
        assert "return 0" in modified


def test_repeated_patch_generation_idempotency() -> None:
    """Repeatedly applying or generating patch does not introduce duplicate logs."""
    source = (
        "import logging\n"
        "logger = logging.getLogger(__name__)\n\n"
        "def task():\n"
        "    try:\n"
        "        boom()\n"
        "    except Exception:\n"
        "        pass\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        target_file = repo_path / "module.py"
        target_file.write_text(source, encoding="utf-8")

        finding = make_finding(line_start=7)
        planner = PatchPlanner()

        # 1. First planning and application
        plan1 = planner.plan_patch(finding, repo_path=repo_path)
        assert plan1.status == PatchStatus.PLANNED
        res1 = apply_patch(plan1, repo_path=repo_path)
        assert res1.status == PatchStatus.APPLIED

        # 2. Second planning attempt on the now-instrumented file
        plan2 = planner.plan_patch(finding, repo_path=repo_path)
        assert plan2.status == PatchStatus.REFUSED
        assert "already contains recognized logging" in (plan2.refusal_reason or "")


def test_validator_rejects_altered_control_flow() -> None:
    """Validator rejects patch if return statement is removed or altered."""
    original = "def foo():\n    try:\n        pass\n    except Exception:\n        return 42\n"
    # Modified altered return 42 into pass
    bad_modified = "def foo():\n    try:\n        pass\n    except Exception:\n        logger.exception('err')\n        pass\n"

    valid, err = validate_patch(original, bad_modified, target_line=4)
    assert valid is False
    assert "Control flow altered" in (err or "")


def test_cli_patch_dry_run_does_not_modify_file() -> None:
    """CLI `relog patch` in dry-run mode prints diff and leaves file untouched."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        code_file = repo_path / "service.py"
        code_file.write_text(
            "def worker():\n"
            "    try:\n"
            "        process()\n"
            "    except RuntimeError:\n"
            "        pass\n",
            encoding="utf-8",
        )

        # First scan to see findings
        result = runner.invoke(app, ["patch", tmp_dir, "--finding", "RL-001", "--dry-run"])
        # Should succeed, show diff, and leave file unmodified
        assert result.exit_code == 0
        assert "Unified Diff" in result.output
        assert "Dry-run mode" in result.output
        assert "logger.exception" not in code_file.read_text(encoding="utf-8")


def test_cli_patch_apply_with_yes_modifies_file() -> None:
    """CLI `relog patch --apply --yes` successfully applies the patch to disk."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir)
        code_file = repo_path / "service.py"
        code_file.write_text(
            "def worker():\n"
            "    try:\n"
            "        process()\n"
            "    except RuntimeError:\n"
            "        pass\n",
            encoding="utf-8",
        )

        result = runner.invoke(app, ["patch", tmp_dir, "--finding", "RL-001", "--apply", "-y"])
        assert result.exit_code == 0
        assert "Patch successfully applied" in result.output
        content_after = code_file.read_text(encoding="utf-8")
        assert "logger.exception" in content_after
        assert "import logging" in content_after


def test_cli_patch_nonexistent_finding() -> None:
    """CLI `relog patch` with nonexistent finding ID exits with error."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        result = runner.invoke(app, ["patch", tmp_dir, "--finding", "RL-999"])
        assert result.exit_code != 0
        assert "was not found" in result.output
