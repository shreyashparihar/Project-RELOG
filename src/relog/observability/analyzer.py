"""Observability analyzer that inspects logging, application handlers, and error propagation."""

import ast
from collections.abc import Sequence

from relog.models import Finding, FindingStatus, Severity
from relog.observability.app_handlers import find_app_exception_handlers
from relog.observability.logger_detector import find_module_loggers
from relog.observability.models import ModuleObservabilityContext
from relog.observability.propagation import find_same_file_propagation
from relog.parser.models import ParsedModule


class ObservabilityAnalyzer:
    """Analyzes existing telemetry and propagation to refine diagnostic findings."""

    def build_module_context(self, module: ParsedModule) -> ModuleObservabilityContext:
        """Extract observability context (loggers, app handlers, propagation) for a parsed module."""
        source_text = "\n".join(module.raw_lines)
        try:
            tree = ast.parse(source_text, filename=module.file_path)
        except Exception:
            return ModuleObservabilityContext(file_path=module.file_path)

        loggers = find_module_loggers(tree)
        app_handlers = find_app_exception_handlers(tree)
        local_calls = find_same_file_propagation(tree, module)

        return ModuleObservabilityContext(
            file_path=module.file_path,
            logger_definitions=loggers,
            app_exception_handlers=app_handlers,
            local_calls=local_calls,
        )

    def analyze(
        self,
        modules: Sequence[ParsedModule],
        findings: list[Finding],
    ) -> list[Finding]:
        """Enrich and reclassify findings based on observability and propagation evidence."""
        contexts: dict[str, ModuleObservabilityContext] = {
            m.file_path: self.build_module_context(m) for m in modules
        }

        refined_findings: list[Finding] = []

        for finding in findings:
            ctx = contexts.get(finding.file)
            if not ctx:
                refined_findings.append(finding)
                continue

            # Standard telemetry disclaimer per Requirement 8
            telemetry_disclaimer = (
                "Absence of a local logger in this handler does not prove absence of "
                "framework middleware, global exception handlers, distributed tracing, "
                "or external observability sidecars."
            )
            if telemetry_disclaimer not in finding.limitations:
                finding.limitations.append(telemetry_disclaimer)

            # Record logger definitions present in the same file
            if ctx.logger_definitions:
                finding.evidence["module_logger_definitions"] = [
                    d.variable_name for d in ctx.logger_definitions
                ]

            # Record application-level exception handlers (e.g., FastAPI) in the same file
            if ctx.app_exception_handlers:
                finding.evidence["app_exception_handlers"] = [
                    {
                        "function": h.function_name,
                        "handled_exception": h.handled_exception,
                        "has_logging": h.has_logging,
                    }
                    for h in ctx.app_exception_handlers
                ]

            # 1. Swallowed exceptions
            if finding.category == "swallowed_exception":
                # Swallowed exceptions NEVER propagate outside their local handler
                finding.evidence["propagation_blocked"] = True
                finding.evidence["propagation_note"] = (
                    "Exception is suppressed locally and cannot propagate to "
                    "callers or application exception handlers."
                )
                refined_findings.append(finding)
                continue

            # 2. Re-raised exceptions without local log
            if finding.category == "reraised_without_log" and finding.function:
                # Check if a caller in the same file catches and logs this call
                capturing_callers = [
                    c for c in ctx.local_calls
                    if c.callee_func == finding.function and c.enclosing_handler_has_logging
                ]

                if capturing_callers:
                    caller = capturing_callers[0]
                    finding.status = FindingStatus.ALREADY_INSTRUMENTED
                    finding.severity = Severity.LOW
                    finding.confidence = 0.90
                    finding.category = "propagated_and_instrumented"
                    finding.evidence["captured_by_caller"] = {
                        "caller_function": caller.caller_func,
                        "line": caller.line,
                        "handler_has_logging": True,
                    }
                    finding.explanation = (
                        f"Exception in `{finding.function}` propagates to `{caller.caller_func}` "
                        f"(line {caller.line}), where it is caught by an enclosing try/except "
                        "block with recognized logging."
                    )
                    finding.recommendation = "Maintain caller exception handling and logging."
                else:
                    # Check if module defines an app exception handler (FastAPI app handler)
                    logging_app_handlers = [h for h in ctx.app_exception_handlers if h.has_logging]
                    if logging_app_handlers:
                        finding.evidence["module_app_handler_available"] = True
                        finding.explanation += (
                            f" Note: module defines application exception handler "
                            f"`{logging_app_handlers[0].function_name}` which logs upon propagation."
                        )
                refined_findings.append(finding)
                continue

            # 3. External / Database boundaries
            if finding.category in {"external_boundary", "database_boundary"}:
                finding.status = FindingStatus.INFORMATIONAL
                finding.limitations.append(
                    "Cross-file middleware or global error handlers may handle boundary failures."
                )
                refined_findings.append(finding)
                continue

            refined_findings.append(finding)

        return refined_findings

