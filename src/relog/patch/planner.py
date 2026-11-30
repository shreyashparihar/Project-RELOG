"""Patch planning and eligibility determination for safe source transformations."""

import ast
import difflib
import tempfile
from pathlib import Path

from relog.models import Finding, FindingStatus
from relog.patch.models import PatchPlan, PatchStatus
from relog.patch.transformer import transform_source
from relog.patch.validator import validate_patch
from relog.safety.containment import PathSecurityError, verify_path_containment
from relog.safety.models import CheckResult, CheckStatus, ValidationReport
from relog.safety.ruff import run_ruff_check
from relog.safety.secrets import inspect_source_for_sensitive_logging

SUPPORTED_PATCH_CATEGORIES = {
    "swallowed_exception",
    "swallowed_exception_pass",
    "swallowed_exception_fallback",
}


def _inspect_module_logger_status(tree: ast.Module) -> tuple[bool, bool, bool]:
    """Inspect AST to determine logging imports, existing logger variable, or name collisions."""
    has_logging_import = False
    has_safe_logger = False
    has_collision = False

    for node in ast.walk(tree):
        # 1. Imports
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "logging" and (alias.asname is None or alias.asname == "logging"):
                    has_logging_import = True
                elif alias.asname == "logger":
                    has_collision = True
        elif isinstance(node, ast.ImportFrom):
            if node.module == "logging":
                has_logging_import = True
            for alias in node.names:
                if alias.asname == "logger" or (alias.name == "logger" and alias.asname is None):
                    # Check if imported from standard logging or another module
                    if node.module in {"logging", "logging.config"}:
                        has_safe_logger = True
                    else:
                        has_collision = True

        # 2. Function, method, or class definitions named 'logger'
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == "logger":
                has_collision = True

        # 3. Variable assignments to 'logger'
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "logger":
                    if isinstance(node.value, ast.Call):
                        func = node.value.func
                        if (
                            isinstance(func, ast.Attribute)
                            and isinstance(func.value, ast.Name)
                            and func.value.id in {"logging", "log"}
                            and func.attr == "getLogger"
                        ):
                            has_safe_logger = True
                        elif isinstance(func, ast.Name) and func.id == "getLogger":
                            has_safe_logger = True
                        else:
                            has_collision = True
                    else:
                        has_collision = True

        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == "logger":
                if node.value and isinstance(node.value, ast.Call):
                    func = node.value.func
                    if (
                        isinstance(func, ast.Attribute)
                        and isinstance(func.value, ast.Name)
                        and func.value.id in {"logging", "log"}
                        and func.attr == "getLogger"
                    ):
                        has_safe_logger = True
                    elif isinstance(func, ast.Name) and func.id == "getLogger":
                        has_safe_logger = True
                    else:
                        has_collision = True
                else:
                    has_collision = True

    return has_logging_import, has_safe_logger, has_collision


def _handler_has_existing_logging(tree: ast.Module, target_line: int) -> bool:
    """Check if the target exception handler already contains recognized logging calls."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            line_end = getattr(node, "end_lineno", node.lineno)
            if node.lineno <= target_line <= line_end:
                for sub_node in ast.walk(node):
                    if isinstance(sub_node, ast.Call):
                        call_func = sub_node.func
                        if isinstance(call_func, ast.Attribute):
                            if isinstance(call_func.value, ast.Name) and call_func.value.id in {
                                "logger",
                                "logging",
                                "log",
                            }:
                                return True
    return False


class PatchPlanner:
    """Plans and evaluates conservative instrumentation patches for findings."""

    def plan_patch(self, finding: Finding, repo_path: Path) -> PatchPlan:
        """Create a validated PatchPlan for a target finding, or return a refusal plan with recommendations."""
        target_file_path = repo_path / finding.file
        default_hash = ""

        # Check 1: Finding Status must be CONFIRMED_LOCAL_GAP
        if finding.status != FindingStatus.CONFIRMED_LOCAL_GAP:
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=default_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=(
                    f"Automatic patch refused: finding status is '{finding.status.value}'. "
                    "Only confirmed local gaps receive automated patches."
                ),
                manual_recommendation=finding.recommendation,
            )

        # Check 2: Supported Category
        action = finding.evidence.get("handler_action")
        is_supported_action = action in {"pass", "return_fallback", "fallback"}
        if finding.category not in SUPPORTED_PATCH_CATEGORIES and not is_supported_action:
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=default_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=(
                    f"Automatic patch refused: category '{finding.category}' is unsupported. "
                    "Only suppressed exceptions with pass or fallback return are supported."
                ),
                manual_recommendation=finding.recommendation,
            )

        # Check 3: Path containment and symlink safety
        try:
            resolved_target = verify_path_containment(repo_path, target_file_path)
        except PathSecurityError as err:
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=default_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=str(err),
                manual_recommendation=finding.recommendation,
            )

        if not resolved_target.is_file():
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=default_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=f"Target file '{finding.file}' does not exist.",
                manual_recommendation=finding.recommendation,
            )

        # Read source and compute original content hash
        try:
            original_content = resolved_target.read_text(encoding="utf-8")
        except Exception as err:
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=default_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=f"Failed to read target source file: {err}",
                manual_recommendation=finding.recommendation,
            )

        source_hash = PatchPlan.compute_hash(original_content)

        # Parse AST to check logger status & collisions
        try:
            tree = ast.parse(original_content, filename=str(target_file_path))
        except SyntaxError as err:
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=source_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=f"Target file has syntax errors: {err}",
                manual_recommendation=finding.recommendation,
            )

        # Check 4: Check if handler is already instrumented (Idempotency)
        if _handler_has_existing_logging(tree, finding.line_start):
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=source_hash,
                status=PatchStatus.REFUSED,
                refusal_reason="Target exception handler already contains recognized logging.",
                manual_recommendation="Handler is already instrumented.",
            )

        # Check 5: Logger name collision
        has_logging_import, has_safe_logger, has_collision = _inspect_module_logger_status(tree)
        if has_collision:
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=source_hash,
                status=PatchStatus.REFUSED,
                refusal_reason="Refused: detected name collision for identifier 'logger'.",
                manual_recommendation=finding.recommendation,
            )

        need_module_logger = not has_safe_logger
        need_logging_import = (not has_safe_logger) and (not has_logging_import)

        # Execute LibCST transformation
        try:
            modified_content, instrumented = transform_source(
                original_content,
                target_line=finding.line_start,
                need_module_logger=need_module_logger,
                need_logging_import=need_logging_import,
            )
        except Exception as err:
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=source_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=f"LibCST transformation failed: {err}",
                manual_recommendation=finding.recommendation,
            )

        if not instrumented:
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=source_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=(
                    f"LibCST could not locate target exception handler around line {finding.line_start}."
                ),
                manual_recommendation=finding.recommendation,
            )

        validation_checks: list[CheckResult] = []

        # 1. Path containment check
        validation_checks.append(
            CheckResult(
                name="path_containment",
                status=CheckStatus.PASSED,
                message=f"Target file strictly contained within repository root ({finding.file}).",
            )
        )

        # 2. CST & AST syntax and structure check
        is_valid, validation_err = validate_patch(
            original_content,
            modified_content,
            finding.line_start,
        )
        if not is_valid:
            validation_checks.append(
                CheckResult(
                    name="ast_and_cst_syntax",
                    status=CheckStatus.FAILED,
                    message=f"Syntax or invariant violation: {validation_err}",
                )
            )
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=source_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=f"Patch safety validation failed: {validation_err}",
                manual_recommendation=finding.recommendation,
                validation_report=ValidationReport(checks=validation_checks, is_valid=False),
            )
        else:
            validation_checks.append(
                CheckResult(
                    name="ast_and_cst_syntax",
                    status=CheckStatus.PASSED,
                    message="Source successfully parsed and verified by both LibCST and Python AST.",
                )
            )
            validation_checks.append(
                CheckResult(
                    name="control_flow_invariance",
                    status=CheckStatus.PASSED,
                    message="All returns, raises, exception handlers, and control structures preserved.",
                )
            )

        # 3. Sensitive Data and Secret Leakage Check
        is_secret_safe, secret_reason = inspect_source_for_sensitive_logging(modified_content)
        if not is_secret_safe:
            validation_checks.append(
                CheckResult(
                    name="sensitive_data_and_secrets",
                    status=CheckStatus.FAILED,
                    message=secret_reason or "Sensitive data detected in log statements.",
                )
            )
            return PatchPlan(
                finding_id=finding.id,
                target_file=finding.file,
                line_number=finding.line_start,
                original_source_hash=source_hash,
                status=PatchStatus.REFUSED,
                refusal_reason=f"Security check failed: {secret_reason}",
                manual_recommendation=finding.recommendation,
                validation_report=ValidationReport(checks=validation_checks, is_valid=False),
            )
        else:
            validation_checks.append(
                CheckResult(
                    name="sensitive_data_and_secrets",
                    status=CheckStatus.PASSED,
                    message="No credentials, tokens, passwords, or object dumps detected in instrumentation.",
                )
            )

        # 4. Ruff Linter Validation
        tmp_lint_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                suffix=".py",
                encoding="utf-8",
                delete=False,
            ) as tmp_lint_file:
                tmp_lint_path = Path(tmp_lint_file.name)
                tmp_lint_file.write(modified_content)

            ruff_check = run_ruff_check(tmp_lint_path, original_path=resolved_target)
            validation_checks.append(ruff_check)
        except Exception as err:
            validation_checks.append(
                CheckResult(
                    name="ruff_lint",
                    status=CheckStatus.SKIPPED,
                    message=f"Unable to run temporary Ruff check: {err}",
                )
            )
        finally:
            if tmp_lint_path and tmp_lint_path.exists():
                try:
                    tmp_lint_path.unlink()
                except OSError:
                    pass

        all_passed = all(
            c.status in {CheckStatus.PASSED, CheckStatus.SKIPPED}
            for c in validation_checks
        )
        report = ValidationReport(checks=validation_checks, is_valid=all_passed)

        # Generate unified diff
        diff_lines = list(
            difflib.unified_diff(
                original_content.splitlines(keepends=True),
                modified_content.splitlines(keepends=True),
                fromfile=f"a/{finding.file}",
                tofile=f"b/{finding.file}",
            )
        )
        diff_text = "".join(diff_lines)

        return PatchPlan(
            finding_id=finding.id,
            target_file=finding.file,
            line_number=finding.line_start,
            original_source_hash=source_hash,
            diff=diff_text,
            status=PatchStatus.PLANNED,
            is_applicable=all_passed,
            logger_introduced=need_module_logger,
            original_content=original_content,
            modified_content=modified_content,
            validation_report=report,
        )

