"""Tests for Phase 2 repository scanner and inventory."""

import os
import tempfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from relog.cli import app
from relog.config import RelogSettings
from relog.scanner.scanner import (
    load_gitignore,
    save_inventory_report,
    scan_repository,
)

runner = CliRunner()


def test_scan_empty_directory() -> None:
    """Scanning an empty directory should return an empty but valid inventory."""
    with tempfile.TemporaryDirectory() as temp_dir:
        inventory = scan_repository(Path(temp_dir))
        assert inventory.total_scanned == 0
        assert len(inventory.scanned_files) == 0
        assert inventory.limit_reached is False


def test_scan_nested_python_files() -> None:
    """Discover nested Python files while ignoring non-Python files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "app").mkdir()
        (root / "app" / "core").mkdir()

        (root / "main.py").write_text("print('main')", encoding="utf-8")
        (root / "app" / "utils.py").write_text("def helper(): pass", encoding="utf-8")
        (root / "app" / "core" / "config.py").write_text("VERSION = 1", encoding="utf-8")
        # Non-python file
        (root / "README.md").write_text("# Project", encoding="utf-8")

        inventory = scan_repository(root)
        discovered_paths = [f.path for f in inventory.scanned_files]

        assert "main.py" in discovered_paths
        assert "app/utils.py" in discovered_paths
        assert "app/core/config.py" in discovered_paths
        assert "README.md" not in discovered_paths
        assert inventory.total_scanned == 3


def test_scan_default_exclusions() -> None:
    """Default excluded directories should not be traversed or scanned."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "app").mkdir()
        (root / "app" / "main.py").write_text("print('app')", encoding="utf-8")

        # Excluded directories
        for excluded in [".git", ".venv", "venv", "__pycache__", "node_modules", "build", "dist"]:
            dir_path = root / excluded
            dir_path.mkdir()
            (dir_path / "ignored.py").write_text("bad()", encoding="utf-8")

        inventory = scan_repository(root)
        scanned_paths = [f.path for f in inventory.scanned_files]
        skipped_paths = [f.path for f in inventory.skipped_files]

        assert "app/main.py" in scanned_paths
        assert not any(excluded in p for p in scanned_paths for excluded in [".git", ".venv", "venv"])
        assert any(".git" in p for p in skipped_paths)
        assert any(".venv" in p for p in skipped_paths)
        assert any("__pycache__" in p for p in skipped_paths)


def test_scan_respects_gitignore() -> None:
    """Files and directories matching .gitignore should be skipped."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / ".gitignore").write_text("ignored_module/\nsecret_*.py\n", encoding="utf-8")

        (root / "kept.py").write_text("x = 1", encoding="utf-8")
        (root / "secret_keys.py").write_text("KEY = 123", encoding="utf-8")

        (root / "ignored_module").mkdir()
        (root / "ignored_module" / "sub.py").write_text("y = 2", encoding="utf-8")

        inventory = scan_repository(root)
        scanned_paths = [f.path for f in inventory.scanned_files]
        skipped = {f.path: f.reason for f in inventory.skipped_files}

        assert "kept.py" in scanned_paths
        assert "secret_keys.py" not in scanned_paths
        assert "secret_keys.py" in skipped
        assert skipped["secret_keys.py"] == "gitignore_match"
        assert "ignored_module" in skipped
        assert skipped["ignored_module"] == "gitignore_match"


def test_load_gitignore_missing() -> None:
    """load_gitignore should return None if no .gitignore exists."""
    with tempfile.TemporaryDirectory() as temp_dir:
        assert load_gitignore(Path(temp_dir)) is None


def test_scan_file_size_limit() -> None:
    """Files exceeding max_file_size_bytes should be skipped."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "small.py").write_text("x = 1", encoding="utf-8")
        (root / "large.py").write_text("x = 1" * 1000, encoding="utf-8")

        settings = RelogSettings(max_file_size_bytes=100)
        inventory = scan_repository(root, settings=settings)

        scanned_paths = [f.path for f in inventory.scanned_files]
        skipped = {f.path: f.reason for f in inventory.skipped_files}

        assert "small.py" in scanned_paths
        assert "large.py" not in scanned_paths
        assert "large.py" in skipped
        assert "file_oversize" in skipped["large.py"]


def test_scan_max_files_limit() -> None:
    """Discovery stops when max_files limit is reached."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        for i in range(5):
            (root / f"file_{i}.py").write_text(f"x = {i}", encoding="utf-8")

        settings = RelogSettings(max_files=2)
        inventory = scan_repository(root, settings=settings)

        assert inventory.total_scanned == 2
        assert inventory.limit_reached is True
        skipped = {f.path: f.reason for f in inventory.skipped_files}
        assert any("max_files_limit_reached" in reason for reason in skipped.values())


def test_scan_invalid_paths() -> None:
    """Invalid or nonexistent paths should raise appropriate errors."""
    with pytest.raises(FileNotFoundError):
        scan_repository(Path("non_existent_dir_99999"))

    with tempfile.NamedTemporaryFile() as tmp:
        with pytest.raises(NotADirectoryError):
            scan_repository(Path(tmp.name))


def test_symlink_traversal_safety() -> None:
    """Symlinks pointing outside the repository must not cause traversal outside root."""
    with tempfile.TemporaryDirectory() as outside_dir:
        outside_path = Path(outside_dir)
        (outside_path / "outside_secret.py").write_text("SECRET = True", encoding="utf-8")

        with tempfile.TemporaryDirectory() as repo_dir:
            repo_path = Path(repo_dir)
            (repo_path / "safe.py").write_text("a = 1", encoding="utf-8")

            outside_symlink = repo_path / "link_to_outside"
            try:
                os.symlink(outside_path, outside_symlink, target_is_directory=True)
            except (OSError, NotImplementedError):
                pytest.skip("Symlink creation not supported in this environment")

            inventory = scan_repository(repo_path)
            scanned_paths = [f.path for f in inventory.scanned_files]
            skipped = {f.path: f.reason for f in inventory.skipped_files}

            assert "safe.py" in scanned_paths
            assert "outside_secret.py" not in scanned_paths
            assert "link_to_outside" in skipped
            assert skipped["link_to_outside"] == "symlink_outside_root"


def test_save_inventory_report_safety() -> None:
    """Report saving should succeed for valid paths and refuse overwriting Python files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "main.py").write_text("print('hello')", encoding="utf-8")

        inventory = scan_repository(root)

        # Valid save
        report_path = root / "report.json"
        saved = save_inventory_report(inventory, report_path)
        assert saved.is_file()
        assert "main.py" in saved.read_text(encoding="utf-8")

        # Refuse to overwrite Python source code
        with pytest.raises(ValueError, match="Python extension"):
            save_inventory_report(inventory, root / "another_file.py")

        with pytest.raises(ValueError, match="Python extension"):
            save_inventory_report(inventory, root / "main.py")


def test_cli_scan_integration() -> None:
    """Test `relog scan` via CLI runner."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "sample.py").write_text(
            "try:\n    x = 1\nexcept Exception:\n    pass\n",
            encoding="utf-8",
        )

        # Basic scan
        result = runner.invoke(app, ["scan", str(root)])
        assert result.exit_code == 0
        assert "Audit Summary" in result.output
        assert "RL-001" in result.output
        assert "sample.py" in result.output

        # Scan with report output
        report_file = root / "artifacts" / "scan-inventory.json"
        result_report = runner.invoke(app, ["scan", str(root), "--report", str(report_file)])
        assert result_report.exit_code == 0
        assert report_file.is_file()
        assert "sample.py" in report_file.read_text(encoding="utf-8")

