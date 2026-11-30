"""Safe application of validated patch plans with conflict and hash checks."""

from pathlib import Path

from relog.patch.models import PatchPlan, PatchStatus
from relog.safety.containment import (
    PathSecurityError,
    atomic_write_file,
    verify_path_containment,
)


class PatchApplicationError(Exception):
    """Raised when patch application fails due to conflict or safety violation."""


def apply_patch(plan: PatchPlan, repo_path: Path) -> PatchPlan:
    """Safely write a validated patch plan to disk, verifying source hash hasn't changed."""
    if not plan.is_applicable:
        return plan.model_copy(
            update={
                "status": PatchStatus.REFUSED,
                "refusal_reason": plan.refusal_reason or "Patch is not marked as applicable.",
            }
        )

    target_file_path = repo_path / plan.target_file

    # Verify containment and symlink safety
    try:
        resolved_target = verify_path_containment(repo_path, target_file_path)
    except PathSecurityError as err:
        return plan.model_copy(
            update={
                "status": PatchStatus.CONFLICT,
                "refusal_reason": str(err),
            }
        )

    if not resolved_target.is_file():
        return plan.model_copy(
            update={
                "status": PatchStatus.CONFLICT,
                "refusal_reason": f"Target file '{plan.target_file}' no longer exists on disk.",
            }
        )

    # Read current content and verify source hash hasn't changed
    try:
        current_content = resolved_target.read_text(encoding="utf-8")
    except Exception as err:
        return plan.model_copy(
            update={
                "status": PatchStatus.CONFLICT,
                "refusal_reason": f"Failed to read current file content: {err}",
            }
        )

    current_hash = PatchPlan.compute_hash(current_content)
    if current_hash != plan.original_source_hash:
        return plan.model_copy(
            update={
                "status": PatchStatus.CONFLICT,
                "refusal_reason": (
                    f"Conflict detected: target file '{plan.target_file}' was modified on disk "
                    "since the patch plan was generated. Stale patch application refused."
                ),
            }
        )

    # Atomically write modified source to file preserving permissions
    try:
        atomic_write_file(resolved_target, plan.modified_content)
    except Exception as err:
        return plan.model_copy(
            update={
                "status": PatchStatus.CONFLICT,
                "refusal_reason": f"Failed to atomically write patch to file '{plan.target_file}': {err}",
            }
        )

    return plan.model_copy(update={"status": PatchStatus.APPLIED})

