"""Registry and orchestrator for Relog deterministic detectors."""

from collections.abc import Sequence

from relog.detectors.base import Detector
from relog.detectors.failure_boundaries import FailureBoundariesDetector
from relog.detectors.suppressed_exception import SuppressedExceptionDetector
from relog.detectors.vague_logging import VagueLoggingDetector
from relog.models import AnalysisSource, Finding, FindingStatus, Severity
from relog.parser.models import ParsedModule


def get_default_detectors() -> list[Detector]:
    """Return the set of default deterministic detectors."""
    return [
        SuppressedExceptionDetector(),
        VagueLoggingDetector(),
        FailureBoundariesDetector(),
    ]


def run_detectors(
    modules: Sequence[ParsedModule],
    detectors: Sequence[Detector] | None = None,
) -> list[Finding]:
    """Execute all detectors on parsed modules, deduplicate results, and assign stable IDs."""
    if detectors is None:
        detectors = get_default_detectors()

    raw_findings: list[Finding] = []

    for module in modules:
        # Check if the file failed to parse due to a syntax error
        if module.parse_error:
            err = module.parse_error
            raw_findings.append(
                Finding(
                    id="",
                    file=module.file_path,
                    line_start=err.line or 1,
                    line_end=err.line,
                    category="syntax_error",
                    severity=Severity.HIGH,
                    status=FindingStatus.NEEDS_REVIEW,
                    confidence=1.0,
                    evidence={"parse_error": err.message, "column": err.column},
                    explanation=f"Python syntax error encountered: {err.message}",
                    recommendation="Fix the syntax error so static analysis can inspect this file.",
                    analysis_source=AnalysisSource.STATIC,
                    limitations=["File could not be parsed into an AST."],
                )
            )
            continue

        for detector in detectors:
            findings = detector.detect(module)
            raw_findings.extend(findings)

    # Deduplicate findings by (file, line_start, category)
    seen_keys: set[tuple[str, int, str]] = set()
    deduped: list[Finding] = []
    for f in raw_findings:
        key = (f.file, f.line_start, f.category)
        if key not in seen_keys:
            seen_keys.add(key)
            deduped.append(f)

    # Sort deterministically
    deduped.sort(key=lambda f: (f.file, f.line_start, f.category))

    # Assign stable IDs: RL-001, RL-002, ...
    for idx, f in enumerate(deduped, start=1):
        f.id = f"RL-{idx:03d}"

    return deduped

