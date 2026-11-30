"""Detector for recognizing external HTTP and database failure boundaries."""

from relog.models import AnalysisSource, Finding, FindingStatus, Severity
from relog.parser.models import CallInfo, ParsedModule

HTTP_CALL_PREFIXES: tuple[str, ...] = (
    "requests.get",
    "requests.post",
    "requests.put",
    "requests.delete",
    "requests.patch",
    "requests.request",
    "httpx.get",
    "httpx.post",
    "httpx.put",
    "httpx.delete",
    "httpx.patch",
    "httpx.request",
    "client.get",
    "client.post",
)

DB_CALL_PATTERNS: tuple[str, ...] = (
    "session.commit",
    "session.flush",
    "session.execute",
    "db.session.commit",
    "db.session.flush",
    "connection.execute",
    "cursor.execute",
)


def is_call_inside_try(call: CallInfo, module: ParsedModule) -> bool:
    """Check if a call is contained within any try block body or handler."""
    for try_block in module.try_blocks:
        if try_block.line_start <= call.line_start <= try_block.line_end:
            return True
    return False


class FailureBoundariesDetector:
    """Identifies external HTTP and database boundary calls made without local exception handling."""

    name: str = "failure_boundaries"

    def detect(self, module: ParsedModule) -> list[Finding]:
        findings: list[Finding] = []

        for call in module.calls:
            call_name = call.call_name
            is_http = any(call_name.endswith(p) or call_name == p for p in HTTP_CALL_PREFIXES)
            is_db = any(call_name.endswith(p) or call_name == p for p in DB_CALL_PATTERNS)

            if not (is_http or is_db):
                continue

            # Only report if not wrapped in a local try block
            if is_call_inside_try(call, module):
                continue

            category = "external_boundary" if is_http else "database_boundary"
            boundary_type = "HTTP" if is_http else "Database"

            findings.append(
                Finding(
                    id="",
                    file=module.file_path,
                    line_start=call.line_start,
                    line_end=call.line_end,
                    category=category,
                    severity=Severity.LOW,
                    status=FindingStatus.INFORMATIONAL,
                    confidence=0.55,
                    evidence={
                        "call": call.call_name,
                        "boundary_type": boundary_type,
                        "enclosed_in_local_try": False,
                    },
                    explanation=(
                        f"{boundary_type} boundary call `{call.call_name}` is invoked without a local try/except block. "
                        "Runtime failures may propagate to outer middleware or global error handlers."
                    ),
                    recommendation=(
                        f"Verify that application middleware or an outer handler captures and logs "
                        f"potential {boundary_type} failures."
                    ),
                    analysis_source=AnalysisSource.STATIC,
                    limitations=[
                        "Absence of local handling does not indicate missing telemetry overall. "
                        "Global handlers or sidecars may capture errors."
                    ],
                )
            )

        return findings

