"""Detector for exception handlers that log vague or generic error messages."""

from relog.models import AnalysisSource, Finding, FindingStatus, Severity
from relog.parser.models import ParsedModule

VAGUE_MESSAGES: set[str] = {
    "error",
    "failed",
    "fail",
    "failure",
    "exception",
    "an error occurred",
    "error occurred",
    "something went wrong",
    "operation failed",
    "unexpected error",
    "error handling request",
}


class VagueLoggingDetector:
    """Identifies exception handlers that log only generic messages without traceback or context."""

    name: str = "vague_logging"

    def detect(self, module: ParsedModule) -> list[Finding]:
        findings: list[Finding] = []

        for try_block in module.try_blocks:
            for handler in try_block.handlers:
                for log_call in handler.logging_calls:
                    # If it's logger.exception(...), traceback is automatically attached
                    if log_call.call_name.endswith(".exception"):
                        continue

                    # Check if exc_info was explicitly provided
                    has_exc_info = log_call.kwargs.get("exc_info", "").lower() in {
                        "true",
                        "1",
                        "exception",
                    }
                    if has_exc_info:
                        continue

                    # Inspect the message string
                    msg = (log_call.first_arg_str or "").strip().lower()
                    if msg in VAGUE_MESSAGES or (len(msg) > 0 and len(msg) < 15 and "error" in msg):
                        findings.append(
                            Finding(
                                id="",
                                file=module.file_path,
                                line_start=log_call.line_start,
                                line_end=log_call.line_end,
                                function=try_block.function_name,
                                category="vague_error_log",
                                severity=Severity.MEDIUM,
                                status=FindingStatus.NEEDS_REVIEW,
                                confidence=0.75,
                                evidence={
                                    "call": log_call.call_name,
                                    "message": log_call.first_arg_str,
                                    "exc_info": log_call.kwargs.get("exc_info", "False"),
                                },
                                explanation=(
                                    f"Handler logs a generic message (`\"{log_call.first_arg_str}\"`) "
                                    "without an exception traceback (exc_info=True) or operational context."
                                ),
                                recommendation=(
                                    "Use `logger.exception(...)` or pass `exc_info=True` and include "
                                    "relevant operation identifiers to assist debugging."
                                ),
                                analysis_source=AnalysisSource.STATIC,
                                limitations=["Message heuristics based on static string literals."],
                            )
                        )

        return findings

