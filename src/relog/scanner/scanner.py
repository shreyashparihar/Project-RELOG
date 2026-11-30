"""Safe repository discovery and Python source file inventory."""

from collections.abc import Sequence
from pathlib import Path

import pathspec

from relog.config import RelogSettings, get_settings
from relog.scanner.models import ScanInventory, ScannedFile, SkippedFile

# Directories ignored by default during traversal
DEFAULT_EXCLUDED_DIRS: set[str] = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    "ENV",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "site-packages",
    "node_modules",
    "build",
    "dist",
    ".tox",
    ".nox",
    ".cache",
    ".idea",
    ".vscode",
    "eggs",
    "*.egg-info",
}

# Compiled bytecode and binary Python extensions
DEFAULT_EXCLUDED_PATTERNS: tuple[str, ...] = (
    "*.pyc",
    "*.pyo",
    "*.pyd",
    "*$py.class",
)


def load_gitignore(root: Path) -> pathspec.PathSpec | None:
    """Load and compile .gitignore from the repository root if present."""
    gitignore_path = root / ".gitignore"
    if not gitignore_path.is_file():
        return None

    try:
        content = gitignore_path.read_text(encoding="utf-8", errors="replace")
        lines = [line.strip() for line in content.splitlines()]
        return pathspec.PathSpec.from_lines("gitignore", lines)
    except OSError:
        return None


def scan_repository(
    target_path: Path,
    settings: RelogSettings | None = None,
    extra_exclude_dirs: Sequence[str] | None = None,
) -> ScanInventory:
    """Scan a target repository directory and generate a safe inventory of Python files.

    Performs read-only traversal without executing or importing any scanned code.
    Enforces path containment, symlink restrictions, size limits, and exclusions.
    """
    if settings is None:
        settings = get_settings()

    resolved_root = target_path.resolve()
    if not resolved_root.exists():
        raise FileNotFoundError(f"Target directory does not exist: {target_path}")
    if not resolved_root.is_dir():
        raise NotADirectoryError(f"Target path is not a directory: {target_path}")

    # Check root readability
    try:
        next(resolved_root.iterdir(), None)
    except PermissionError as err:
        raise PermissionError(f"Target directory is not readable: {target_path}") from err

    excluded_dirs = set(DEFAULT_EXCLUDED_DIRS)
    if extra_exclude_dirs:
        excluded_dirs.update(extra_exclude_dirs)

    gitignore_spec = load_gitignore(resolved_root)

    scanned_files: list[ScannedFile] = []
    skipped_files: list[SkippedFile] = []
    limit_reached = False

    dir_queue: list[Path] = [resolved_root]

    while dir_queue:
        current_dir = dir_queue.pop(0)

        try:
            entries = list(current_dir.iterdir())
        except (PermissionError, OSError) as err:
            rel_dir = current_dir.relative_to(resolved_root).as_posix()
            skipped_files.append(
                SkippedFile(
                    path=rel_dir or ".",
                    reason=f"unreadable_directory: {err}",
                )
            )
            continue

        entries.sort(key=lambda p: p.name.lower())

        for entry in entries:
            try:
                # Symlink handling
                if entry.is_symlink():
                    rel_path = entry.relative_to(resolved_root).as_posix()
                    try:
                        resolved_target = entry.resolve()
                        if not resolved_target.is_relative_to(resolved_root):
                            skipped_files.append(
                                SkippedFile(
                                    path=rel_path,
                                    reason="symlink_outside_root",
                                )
                            )
                        else:
                            skipped_files.append(
                                SkippedFile(
                                    path=rel_path,
                                    reason="symlink_ignored",
                                )
                            )
                    except (OSError, RuntimeError) as err:
                        skipped_files.append(
                            SkippedFile(
                                path=rel_path,
                                reason=f"unresolvable_symlink: {err}",
                            )
                        )
                    continue

                rel_path = entry.relative_to(resolved_root).as_posix()

                # Directory handling
                if entry.is_dir():
                    dir_name = entry.name
                    if dir_name in excluded_dirs or any(
                        dir_name.endswith(pat.lstrip("*"))
                        for pat in excluded_dirs
                        if pat.startswith("*")
                    ):
                        skipped_files.append(
                            SkippedFile(
                                path=rel_path,
                                reason=f"excluded_directory: {dir_name}",
                            )
                        )
                        continue

                    if gitignore_spec and (
                        gitignore_spec.match_file(rel_path)
                        or gitignore_spec.match_file(f"{rel_path}/")
                    ):
                        skipped_files.append(
                            SkippedFile(
                                path=rel_path,
                                reason="gitignore_match",
                            )
                        )
                        continue

                    dir_queue.append(entry)
                    continue

                # File handling: only inspect .py files
                if not entry.name.endswith(".py"):
                    continue

                if gitignore_spec and gitignore_spec.match_file(rel_path):
                    skipped_files.append(
                        SkippedFile(
                            path=rel_path,
                            reason="gitignore_match",
                        )
                    )
                    continue

                try:
                    stat_info = entry.stat()
                    file_size = stat_info.st_size
                except (PermissionError, OSError) as err:
                    skipped_files.append(
                        SkippedFile(
                            path=rel_path,
                            reason=f"unreadable_file: {err}",
                        )
                    )
                    continue

                if file_size > settings.max_file_size_bytes:
                    skipped_files.append(
                        SkippedFile(
                            path=rel_path,
                            reason=(
                                f"file_oversize: {file_size} bytes "
                                f"(exceeds {settings.max_file_size_bytes} limit)"
                            ),
                            size_bytes=file_size,
                        )
                    )
                    continue

                if len(scanned_files) >= settings.max_files:
                    limit_reached = True
                    skipped_files.append(
                        SkippedFile(
                            path=rel_path,
                            reason=f"max_files_limit_reached: {settings.max_files}",
                            size_bytes=file_size,
                        )
                    )
                    continue

                scanned_files.append(
                    ScannedFile(
                        path=rel_path,
                        size_bytes=file_size,
                    )
                )

            except Exception as err:
                entry_rel = str(entry)
                try:
                    entry_rel = entry.relative_to(resolved_root).as_posix()
                except Exception:
                    pass
                skipped_files.append(
                    SkippedFile(
                        path=entry_rel,
                        reason=f"scan_error: {err}",
                    )
                )

    scanned_files.sort(key=lambda f: f.path)
    skipped_files.sort(key=lambda f: f.path)

    return ScanInventory(
        repository_root=resolved_root.as_posix(),
        scanned_files=scanned_files,
        skipped_files=skipped_files,
        total_discovered=len(scanned_files) + len(skipped_files),
        total_scanned=len(scanned_files),
        total_skipped=len(skipped_files),
        limit_reached=limit_reached,
    )


def save_inventory_report(inventory: ScanInventory, output_path: Path) -> Path:
    """Save the scan inventory as a formatted JSON report.

    Enforces safety by preventing overwriting of Python source files.
    """
    resolved_output = output_path.resolve()

    # Safety check: Never overwrite Python source files
    if resolved_output.suffix.lower() == ".py":
        raise ValueError(
            f"Safety check failed: output path '{output_path}' has a Python extension. "
            "Relog will not overwrite source code."
        )

    # Prevent overwriting an existing file that is part of the repository inventory
    root_path = Path(inventory.repository_root)
    try:
        if resolved_output.is_relative_to(root_path):
            rel = resolved_output.relative_to(root_path).as_posix()
            if any(f.path == rel for f in inventory.scanned_files):
                raise ValueError(
                    f"Safety check failed: output path '{rel}' matches a scanned source file."
                )
    except (ValueError, RuntimeError):
        pass

    resolved_output.parent.mkdir(parents=True, exist_ok=True)

    json_data = inventory.model_dump_json(indent=2)
    resolved_output.write_text(json_data, encoding="utf-8")
    return resolved_output

