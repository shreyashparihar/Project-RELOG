"""Safe invocation of Ruff linter on modified files using timeouts and process boundaries."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

from relog.safety.models import CheckResult, CheckStatus


def _find_ruff_executable() -> str | None:
    """Locate the ruff executable in the current environment or system PATH."""
    # First check virtual environment Scripts/bin
    venv_dir = Path(sys.executable).parent
    possible_names = ["ruff.exe", "ruff"]
    for name in possible_names:
        candidate = venv_dir / name
        if candidate.is_file():
            return str(candidate)

    # Fallback to system PATH
    return shutil.which("ruff")


def run_ruff_check(
    file_path: Path,
    original_path: Path | None = None,
    timeout_seconds: float = 10.0,
) -> CheckResult:
    """Run Ruff linter on a specific file, isolating errors introduced by the patch."""
    ruff_bin = _find_ruff_executable()
    if not ruff_bin:
        return CheckResult(
            name="ruff_lint",
            status=CheckStatus.SKIPPED,
            message="Ruff binary is not available in virtual environment or PATH.",
        )

    cmd = [ruff_bin, "check", "--output-format=concise", str(file_path.resolve())]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
            shell=False,
        )
        if proc.returncode == 0:
            return CheckResult(
                name="ruff_lint",
                status=CheckStatus.PASSED,
                message="Ruff static lint check passed cleanly.",
            )

        # If original file had existing lint issues, check if new errors were added
        if original_path and original_path.is_file():
            orig_cmd = [ruff_bin, "check", "--output-format=concise", str(original_path.resolve())]
            orig_proc = subprocess.run(
                orig_cmd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
                shell=False,
            )
            orig_codes = set(re.findall(r"\b([A-Z][0-9]{3,4})\b", orig_proc.stdout or ""))
            mod_codes = set(re.findall(r"\b([A-Z][0-9]{3,4})\b", proc.stdout or ""))

            new_codes = mod_codes - orig_codes
            # I001 (import sorting) is cosmetic for injected module-level loggers
            new_codes.discard("I001")

            if not new_codes:
                return CheckResult(
                    name="ruff_lint",
                    status=CheckStatus.PASSED,
                    message="Ruff lint check passed (no new violations introduced by patch).",
                )

        stderr_or_out = proc.stdout.strip() or proc.stderr.strip()
        return CheckResult(
            name="ruff_lint",
            status=CheckStatus.FAILED,
            message=f"Ruff detected linting issues: {stderr_or_out}",
        )

    except subprocess.TimeoutExpired:
        return CheckResult(
            name="ruff_lint",
            status=CheckStatus.FAILED,
            message=f"Ruff check timed out after {timeout_seconds}s.",
        )
    except Exception as err:
        return CheckResult(
            name="ruff_lint",
            status=CheckStatus.FAILED,
            message=f"Failed to execute Ruff check: {err}",
        )
