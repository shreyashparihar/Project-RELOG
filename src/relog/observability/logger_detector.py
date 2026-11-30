"""Detector for recognized logger instances and assignments in source code."""

import ast

from relog.observability.models import LoggerDefinition


def get_call_target_name(node: ast.AST) -> str:
    """Extract callable target name from an AST node."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        val = get_call_target_name(node.value)
        return f"{val}.{node.attr}" if val else node.attr
    return ""


def find_module_loggers(tree: ast.AST) -> list[LoggerDefinition]:
    """Identify logger variables assigned via logging.getLogger() or getLogger()."""
    loggers: list[LoggerDefinition] = []

    for node in ast.walk(tree):
        # Match standard assignments: logger = logging.getLogger(...)
        if isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Call):
                func_name = get_call_target_name(node.value.func)
                if func_name in {"logging.getLogger", "getLogger", "log.getLogger"}:
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            loggers.append(
                                LoggerDefinition(
                                    variable_name=target.id,
                                    line=node.lineno,
                                    is_standard_logging=True,
                                )
                            )

    return loggers

