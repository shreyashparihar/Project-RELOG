"""Detector for application-level exception handlers (e.g., FastAPI decorators)."""

import ast

from relog.observability.models import AppExceptionHandler
from relog.parser.parser import is_logging_call


def get_decorator_name(node: ast.AST) -> str:
    """Extract decorator name from an AST decorator expression."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        val = get_decorator_name(node.value)
        return f"{val}.{node.attr}" if val else node.attr
    if isinstance(node, ast.Call):
        return get_decorator_name(node.func)
    return ""


def find_app_exception_handlers(tree: ast.AST) -> list[AppExceptionHandler]:
    """Find functions decorated with @app.exception_handler(...) or @router.exception_handler(...)."""
    handlers: list[AppExceptionHandler] = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in node.decorator_list:
                dec_name = get_decorator_name(decorator)
                if dec_name.endswith("exception_handler"):
                    handled_exc = "Exception"
                    if isinstance(decorator, ast.Call) and decorator.args:
                        arg0 = decorator.args[0]
                        if isinstance(arg0, ast.Name):
                            handled_exc = arg0.id
                        elif isinstance(arg0, ast.Attribute):
                            handled_exc = arg0.attr

                    # Check if handler body contains a logging call
                    has_logging = False
                    for child in ast.walk(node):
                        if isinstance(child, ast.Call):
                            from relog.parser.parser import get_call_name
                            cname = get_call_name(child.func)
                            if is_logging_call(cname):
                                has_logging = True
                                break

                    line_end = node.end_lineno if node.end_lineno is not None else node.lineno
                    handlers.append(
                        AppExceptionHandler(
                            function_name=node.name,
                            handled_exception=handled_exc,
                            line_start=node.lineno,
                            line_end=line_end,
                            decorator_repr=dec_name,
                            has_logging=has_logging,
                        )
                    )

    return handlers

