"""Safe test execution policy enforcing container isolation and untrusted code warnings."""

import shutil
import subprocess
from pathlib import Path

from relog.safety.models import CheckResult, CheckStatus


class SafeTestRunner:
    """Manages strictly opt-in, container-isolated repository test execution."""

    @classmethod
    def is_docker_available(cls) -> bool:
        """Check whether Docker CLI is available on the host system."""
        return shutil.which("docker") is not None

    @classmethod
    def run_isolated_tests(
        cls,
        repo_path: Path,
        confirmed_untrusted: bool = False,
        timeout_seconds: float = 60.0,
    ) -> CheckResult:
        """Execute tests inside a restricted container if confirmed and available; refuse otherwise."""
        # Policy Check 1: Must be explicitly confirmed
        if not confirmed_untrusted:
            return CheckResult(
                name="isolated_tests",
                status=CheckStatus.SKIPPED,
                message=(
                    "Repository test execution skipped: running repository tests executes untrusted code. "
                    "Explicit confirmation is required (--confirm-untrusted-tests)."
                ),
            )

        # Policy Check 2: Docker isolation check
        if not cls.is_docker_available():
            return CheckResult(
                name="isolated_tests",
                status=CheckStatus.SKIPPED,
                message=(
                    "Container isolation unavailable: Docker is not installed or not in PATH. "
                    "Relog refuses to execute untrusted repository tests on the host system. "
                    "Run tests manually in an isolated environment."
                ),
            )

        # Policy Check 3: Daemon check
        try:
            daemon_check = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                timeout=5.0,
                check=False,
            )
            if daemon_check.returncode != 0:
                return CheckResult(
                    name="isolated_tests",
                    status=CheckStatus.SKIPPED,
                    message="Docker daemon is not responsive. Safe container execution skipped.",
                )
        except Exception:
            return CheckResult(
                name="isolated_tests",
                status=CheckStatus.SKIPPED,
                message="Unable to communicate with Docker daemon. Safe container execution skipped.",
            )

        # Run bounded container with no network and read-only mount
        resolved_repo = repo_path.resolve()
        cmd = [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--memory",
            "512m",
            "-v",
            f"{resolved_repo}:/workspace:ro",
            "-w",
            "/workspace",
            "python:3.11-slim",
            "pytest",
        ]

        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
            if res.returncode == 0:
                return CheckResult(
                    name="isolated_tests",
                    status=CheckStatus.PASSED,
                    message="Isolated container tests passed cleanly.",
                )
            else:
                return CheckResult(
                    name="isolated_tests",
                    status=CheckStatus.FAILED,
                    message=f"Container tests failed (exit code {res.returncode}): {res.stderr or res.stdout}",
                )
        except subprocess.TimeoutExpired:
            return CheckResult(
                name="isolated_tests",
                status=CheckStatus.FAILED,
                message=f"Container tests timed out after {timeout_seconds}s.",
            )
        except Exception as err:
            return CheckResult(
                name="isolated_tests",
                status=CheckStatus.FAILED,
                message=f"Failed to execute container tests: {err}",
            )
