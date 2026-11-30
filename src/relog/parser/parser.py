"""AST parser and structural feature extractor for Python source files."""

import ast
from pathlib import Path

from relog.parser.models import (
    CallInfo,
    FunctionInfo,
    HandlerInfo,
    ParsedModule,
    ParseError,
    TryBlockInfo,
)

LOGGING_METHODS: set[str] = {
    "exception",
    "error",
    "warning",
    "critical",
    "info",
    "debug",
    "log",
}


def get_call_name(node: ast.AST) -> str:
    """Recursively reconstruct the callable name from an AST node."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        value_name = get_call_name(node.value)
        return f"{value_name}.{node.attr}" if value_name else node.attr
    return ""


def is_logging_call(call_name: str) -> bool:
    """Determine whether a call name matches standard Python logging patterns."""
    parts = call_name.split(".")
    if not parts:
        return False

    method = parts[-1]
    if method not in LOGGING_METHODS:
        return False

    obj = parts[0]
    return (
        obj in {"logger", "logging", "_logger", "log"}
        or "logger" in obj.lower()
        or (len(parts) >= 2 and parts[-2] in {"logger", "logging", "log"})
    )


def extract_call_info(node: ast.Call) -> CallInfo:
    """Extract structured call metadata from an AST Call node."""
    call_name = get_call_name(node.func)
    first_arg_str: str | None = None

    if node.args and isinstance(node.args[0], ast.Constant):
        if isinstance(node.args[0].value, str):
            first_arg_str = node.args[0].value

    kwargs: dict[str, str] = {}
    for kw in node.keywords:
        if kw.arg:
            if isinstance(kw.value, ast.Constant):
                kwargs[kw.arg] = str(kw.value.value)
            elif isinstance(kw.value, ast.Name):
                kwargs[kw.arg] = kw.value.id

    line_end = node.end_lineno if node.end_lineno is not None else node.lineno
    return CallInfo(
        call_name=call_name,
        line_start=node.lineno,
        line_end=line_end,
        args_count=len(node.args),
        kwargs=kwargs,
        first_arg_str=first_arg_str,
    )


def get_exc_type_name(node: ast.AST | None) -> str | None:
    """Format the caught exception type as a readable string."""
    if node is None:
        return None
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return get_call_name(node)
    if isinstance(node, ast.Tuple):
        elts = [get_exc_type_name(e) for e in node.elts]
        return f"({', '.join(filter(None, elts))})"
    return "Exception"


def is_fallback_return(return_node: ast.Return) -> tuple[bool, str | None]:
    """Check if a return statement returns None, False, or an empty literal fallback."""
    if return_node.value is None:
        return True, "None"

    val = return_node.value
    if isinstance(val, ast.Constant):
        if val.value is None:
            return True, "None"
        if val.value is False:
            return True, "False"
        if val.value == "":
            return True, "''"
        if val.value == 0:
            return True, "0"
        return True, repr(val.value)

    if isinstance(val, ast.List) and not val.elts:
        return True, "[]"
    if isinstance(val, ast.Dict) and not val.keys:
        return True, "{}"
    if isinstance(val, ast.Set) and not val.elts:
        return True, "set()"

    return False, None


class StructuralASTVisitor(ast.NodeVisitor):
    """Walks the AST and collects functions, try/except blocks, and calls."""

    def __init__(self, raw_lines: list[str]) -> None:
        self.raw_lines = raw_lines
        self.functions: list[FunctionInfo] = []
        self.try_blocks: list[TryBlockInfo] = []
        self.all_calls: list[CallInfo] = []
        self._current_function: FunctionInfo | None = None

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_func(node, is_async=False)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_func(node, is_async=True)

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef, is_async: bool) -> None:
        line_end = node.end_lineno if node.end_lineno is not None else node.lineno
        func_info = FunctionInfo(
            name=node.name,
            is_async=is_async,
            line_start=node.lineno,
            line_end=line_end,
        )
        prev_func = self._current_function
        self._current_function = func_info

        self.generic_visit(node)

        self._current_function = prev_func
        self.functions.append(func_info)

    def visit_Call(self, node: ast.Call) -> None:
        call_info = extract_call_info(node)
        self.all_calls.append(call_info)
        if self._current_function:
            self._current_function.calls.append(call_info)
        self.generic_visit(node)

    def visit_Try(self, node: ast.Try) -> None:
        func_name = self._current_function.name if self._current_function else None
        line_end = node.end_lineno if node.end_lineno is not None else node.lineno

        body_calls: list[CallInfo] = []
        for stmt in node.body:
            for child in ast.walk(stmt):
                if isinstance(child, ast.Call):
                    body_calls.append(extract_call_info(child))

        handlers: list[HandlerInfo] = []
        for handler in node.handlers:
            h_start = handler.lineno
            h_end = handler.end_lineno if handler.end_lineno is not None else h_start

            has_pass = any(isinstance(stmt, ast.Pass) for stmt in handler.body)
            has_return = any(isinstance(stmt, ast.Return) for stmt in handler.body)
            has_raise = any(isinstance(stmt, ast.Raise) for stmt in handler.body)

            returns_fallback = False
            fallback_repr: str | None = None
            for stmt in handler.body:
                if isinstance(stmt, ast.Return):
                    is_fb, rep = is_fallback_return(stmt)
                    if is_fb:
                        returns_fallback = True
                        fallback_repr = rep
                        break

            exc_var = handler.name
            is_reraise = False
            for stmt in handler.body:
                if isinstance(stmt, ast.Raise):
                    if stmt.exc is None:
                        is_reraise = True
                        break
                    if exc_var and isinstance(stmt.exc, ast.Name) and stmt.exc.id == exc_var:
                        is_reraise = True
                        break

            handler_calls: list[CallInfo] = []
            logging_calls: list[CallInfo] = []
            for stmt in handler.body:
                for child in ast.walk(stmt):
                    if isinstance(child, ast.Call):
                        c_info = extract_call_info(child)
                        handler_calls.append(c_info)
                        if is_logging_call(c_info.call_name):
                            logging_calls.append(c_info)

            snippet_lines = self.raw_lines[max(0, h_start - 1) : min(len(self.raw_lines), h_end)]
            snippet = "\n".join(snippet_lines[:25])

            handlers.append(
                HandlerInfo(
                    line_start=h_start,
                    line_end=h_end,
                    exc_type_name=get_exc_type_name(handler.type),
                    exc_var_name=exc_var,
                    has_pass=has_pass,
                    has_return=has_return,
                    returns_fallback=returns_fallback,
                    fallback_literal_repr=fallback_repr,
                    has_raise=has_raise,
                    is_reraise=is_reraise,
                    calls=handler_calls,
                    logging_calls=logging_calls,
                    raw_snippet=snippet,
                )
            )

        try_info = TryBlockInfo(
            line_start=node.lineno,
            line_end=line_end,
            handlers=handlers,
            calls_in_body=body_calls,
            function_name=func_name,
        )
        self.try_blocks.append(try_info)
        if self._current_function:
            self._current_function.try_blocks.append(try_info)

        self.generic_visit(node)


def parse_source(source_text: str, file_path: str) -> ParsedModule:
    """Parse Python source code into structural AST metadata safely without executing code."""
    raw_lines = source_text.splitlines()

    try:
        tree = ast.parse(source_text, filename=file_path)
    except SyntaxError as err:
        return ParsedModule(
            file_path=file_path,
            parse_error=ParseError(
                file=file_path,
                line=err.lineno,
                column=err.offset,
                message=err.msg or "Syntax error in Python source",
            ),
            raw_lines=raw_lines,
        )
    except Exception as err:
        return ParsedModule(
            file_path=file_path,
            parse_error=ParseError(
                file=file_path,
                message=f"Parser failure: {err}",
            ),
            raw_lines=raw_lines,
        )

    visitor = StructuralASTVisitor(raw_lines)
    visitor.visit(tree)

    return ParsedModule(
        file_path=file_path,
        functions=visitor.functions,
        try_blocks=visitor.try_blocks,
        calls=visitor.all_calls,
        raw_lines=raw_lines,
    )


def parse_file(file_path: Path, repository_root: Path | None = None) -> ParsedModule:
    """Read and parse a Python source file from disk safely."""
    rel_path = (
        file_path.relative_to(repository_root).as_posix()
        if repository_root
        else file_path.as_posix()
    )

    try:
        source_text = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError as err:
        return ParsedModule(
            file_path=rel_path,
            parse_error=ParseError(
                file=rel_path,
                message=f"Failed to read file: {err}",
            ),
        )

    return parse_source(source_text, rel_path)

