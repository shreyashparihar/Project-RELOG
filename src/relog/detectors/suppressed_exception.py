"""Detector for exception handlers that swallow or suppress exceptions."""

from relog.models import AnalysisSource, Finding, FindingStatus, Severity
from relog.parser.models import ParsedModule


class SuppressedExceptionDetector:
    """Detects exception handlers that suppress errors without adequate telemetry or propagation."""

    name: str = "suppressed_exception"

    def detect(self, module: ParsedModule) -> list[Finding]:
        findings: list[Finding] = []

        for try_block in module.try_blocks:
            for handler in try_block.handlers:
                has_logging = len(handler.logging_calls) > 0
                has_reraise = handler.is_reraise

                # Case 1: Handler has recognized logging
                if has_logging:
                    findings.append(
                        Finding(
                            id="",  # Registry assigns stable ID
                            file=module.file_path,
                            line_start=handler.line_start,
                            line_end=handler.line_end,
                            function=try_block.function_name,
                            category="instrumented_handler",
                            severity=Severity.LOW,
                            status=FindingStatus.ALREADY_INSTRUMENTED,
                            confidence=0.95,
                            evidence={
                                "caught_exception": handler.exc_type_name,
                                "logging_calls": [c.call_name for c in handler.logging_calls],
                                "is_reraise": has_reraise,
                            },
                            explanation=(
                                f"Exception handler catches `{handler.exc_type_name or 'Exception'}` "
                                f"with recognized logging call(s): "
                                f"{', '.join(c.call_name for c in handler.logging_calls)}."
                            ),
                            recommendation="Maintain existing logging coverage.",
                            analysis_source=AnalysisSource.STATIC,
                            limitations=["Local static AST inspection only."],
                        )
                    )
                    continue

                # Case 2: Handler re-raises without local logging
                if has_reraise:
                    findings.append(
                        Finding(
                            id="",
                            file=module.file_path,
                            line_start=handler.line_start,
                            line_end=handler.line_end,
                            function=try_block.function_name,
                            category="reraised_without_log",
                            severity=Severity.LOW,
                            status=FindingStatus.NEEDS_REVIEW,
                            confidence=0.60,
                            evidence={
                                "caught_exception": handler.exc_type_name,
                                "is_reraise": True,
                                "has_logging": False,
                            },
                            explanation=(
                                f"Exception `{handler.exc_type_name or 'Exception'}` is re-raised "
                                "without local logging. Review whether higher-level middleware captures it."
                            ),
                            recommendation=(
                                "Verify that an outer middleware or global error handler captures "
                                "and logs this re-raised exception."
                            ),
                            analysis_source=AnalysisSource.STATIC,
                            limitations=[
                                "Global or framework-level error handlers cannot be verified from local AST."
                            ],
                        )
                    )
                    continue

                # Case 3: Handler swallows with pass
                if handler.has_pass:
                    findings.append(
                        Finding(
                            id="",
                            file=module.file_path,
                            line_start=handler.line_start,
                            line_end=handler.line_end,
                            function=try_block.function_name,
                            category="swallowed_exception",
                            severity=Severity.HIGH,
                            status=FindingStatus.CONFIRMED_LOCAL_GAP,
                            confidence=0.95,
                            evidence={
                                "handler_action": "pass",
                                "caught_exception": handler.exc_type_name,
                                "has_logging": False,
                                "has_reraise": False,
                            },
                            explanation=(
                                f"Exception `{handler.exc_type_name or 'Exception'}` is swallowed with `pass` "
                                "without logging or re-raising. This completely conceals runtime failures."
                            ),
                            recommendation=(
                                "Log the caught exception with traceback context (e.g., logger.exception) "
                                "or re-raise it."
                            ),
                            analysis_source=AnalysisSource.STATIC,
                            limitations=["Local file analysis only."],
                        )
                    )
                    continue

                # Case 4: Handler swallows with fallback return literal (None, False, empty literal)
                if handler.returns_fallback:
                    findings.append(
                        Finding(
                            id="",
                            file=module.file_path,
                            line_start=handler.line_start,
                            line_end=handler.line_end,
                            function=try_block.function_name,
                            category="swallowed_exception",
                            severity=Severity.HIGH,
                            status=FindingStatus.CONFIRMED_LOCAL_GAP,
                            confidence=0.90,
                            evidence={
                                "handler_action": f"return {handler.fallback_literal_repr}",
                                "caught_exception": handler.exc_type_name,
                                "has_logging": False,
                                "has_reraise": False,
                            },
                            explanation=(
                                f"Exception `{handler.exc_type_name or 'Exception'}` is swallowed by returning "
                                f"a fallback value (`{handler.fallback_literal_repr}`) without logging."
                            ),
                            recommendation=(
                                "Log the caught exception before returning the fallback value, "
                                "or propagate the failure."
                            ),
                            analysis_source=AnalysisSource.STATIC,
                            limitations=["Local file analysis only."],
                        )
                    )
                    continue

                # Case 5: Handler returns expression without logging or re-raising
                if handler.has_return:
                    findings.append(
                        Finding(
                            id="",
                            file=module.file_path,
                            line_start=handler.line_start,
                            line_end=handler.line_end,
                            function=try_block.function_name,
                            category="swallowed_exception",
                            severity=Severity.MEDIUM,
                            status=FindingStatus.NEEDS_REVIEW,
                            confidence=0.75,
                            evidence={
                                "handler_action": "return",
                                "caught_exception": handler.exc_type_name,
                                "has_logging": False,
                                "has_reraise": False,
                            },
                            explanation=(
                                f"Exception `{handler.exc_type_name or 'Exception'}` handler returns without "
                                "local logging or re-raising. Context may be lost."
                            ),
                            recommendation=(
                                "Review whether an exception log should be recorded before returning."
                            ),
                            analysis_source=AnalysisSource.STATIC,
                            limitations=["Local file analysis only."],
                        )
                    )

        return findings

