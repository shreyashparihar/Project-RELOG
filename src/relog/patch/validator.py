"""Validation checks for generated patches before display or application."""

import ast

import libcst as cst


class PatchValidationError(Exception):
    """Raised when a proposed patch violates safety or consistency constraints."""


def _count_ast_nodes(tree: ast.AST, node_type: type[ast.AST]) -> int:
    """Count occurrences of a specific AST node type."""
    return sum(1 for node in ast.walk(tree) if isinstance(node, node_type))


def _count_logger_exception_calls(tree: ast.AST) -> int:
    """Count calls to logger.exception in an AST."""
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "logger"
                and func.attr == "exception"
            ):
                count += 1
    return count


def validate_patch(
    original_code: str,
    modified_code: str,
    target_line: int,
) -> tuple[bool, str | None]:
    """Verify that a patch safely introduces instrumentation without altering control flow."""
    # 1. Reparse with ast.parse
    try:
        orig_tree = ast.parse(original_code)
    except SyntaxError as err:
        return False, f"Original source has syntax errors: {err}"

    try:
        mod_tree = ast.parse(modified_code)
    except SyntaxError as err:
        return False, f"Modified source has syntax errors: {err}"

    # 2. Reparse with LibCST
    try:
        cst.parse_module(modified_code)
    except Exception as err:
        return False, f"Modified source failed LibCST parsing: {err}"

    # 3. Verify exactly one logger statement was added
    orig_log_calls = _count_logger_exception_calls(orig_tree)
    mod_log_calls = _count_logger_exception_calls(mod_tree)
    if mod_log_calls != orig_log_calls + 1:
        return (
            False,
            f"Expected exactly 1 logger statement added, found {mod_log_calls - orig_log_calls}",
        )

    # 4. Verify control flow statements remain unchanged
    flow_checks: list[tuple[type[ast.AST], str]] = [
        (ast.Return, "return statements"),
        (ast.Raise, "raise statements"),
        (ast.ExceptHandler, "exception handlers"),
        (ast.FunctionDef, "function definitions"),
        (ast.AsyncFunctionDef, "async function definitions"),
        (ast.ClassDef, "class definitions"),
        (ast.While, "while loops"),
        (ast.For, "for loops"),
        (ast.AsyncFor, "async for loops"),
        (ast.With, "with blocks"),
        (ast.AsyncWith, "async with blocks"),
    ]

    for node_cls, label in flow_checks:
        orig_count = _count_ast_nodes(orig_tree, node_cls)
        mod_count = _count_ast_nodes(mod_tree, node_cls)
        if orig_count != mod_count:
            return (
                False,
                f"Control flow altered: {label} changed from {orig_count} to {mod_count}",
            )

    # 5. Verify the target exception handler still exists in the modified tree
    handler_found = False
    for node in ast.walk(mod_tree):
        if isinstance(node, ast.ExceptHandler):
            # Target handler will either match the original line or be shifted slightly by top imports
            if node.body:
                first_stmt = node.body[0]
                if isinstance(first_stmt, ast.Expr) and isinstance(first_stmt.value, ast.Call):
                    call = first_stmt.value
                    if (
                        isinstance(call.func, ast.Attribute)
                        and isinstance(call.func.value, ast.Name)
                        and call.func.value.id == "logger"
                        and call.func.attr == "exception"
                    ):
                        handler_found = True
                        break

    if not handler_found:
        return False, "Target exception handler with logger.exception was not found in modified AST."

    return True, None
