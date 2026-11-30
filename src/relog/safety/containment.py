"""Path containment, symlink traversal prevention, and atomic file writes."""

import os
import shutil
import tempfile
from pathlib import Path


class PathSecurityError(Exception):
    """Raised when an operation violates repository containment or symlink boundaries."""


def verify_path_containment(repo_root: Path, target_path: Path) -> Path:
    """Ensure target path resolves strictly inside repo_root and is not a symlink."""
    resolved_root = repo_root.resolve()

    if target_path.is_absolute():
        resolved_target = target_path.resolve()
    else:
        # Check if target_path resolves relative to cwd within repo_root
        candidate_cwd = target_path.resolve()
        if candidate_cwd.exists() and candidate_cwd.is_relative_to(resolved_root):
            resolved_target = candidate_cwd
        else:
            resolved_target = (repo_root / target_path).resolve()

    # Verify directory containment
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError as err:
        raise PathSecurityError(
            f"Path containment violation: target '{target_path}' is outside repository root '{repo_root}'."
        ) from err

    # Verify not a symlink
    if resolved_target.is_symlink():
        raise PathSecurityError(
            f"Symlink traversal violation: target '{target_path}' is a symbolic link. "
            "Writing to symbolic links is prohibited."
        )

    return resolved_target


def atomic_write_file(target_path: Path, content: str) -> None:
    """Atomically write content to target_path preserving existing file permissions."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    temp_file = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target_path.parent,
            delete=False,
            prefix=".relog_tmp_",
        ) as tf:
            temp_file = Path(tf.name)
            tf.write(content)

        # Preserve permissions if target exists
        if target_path.exists():
            shutil.copymode(target_path, temp_file)

        # Atomic replacement
        os.replace(temp_file, target_path)

    except Exception:
        if temp_file and temp_file.exists():
            try:
                temp_file.unlink()
            except OSError:
                pass
        raise
