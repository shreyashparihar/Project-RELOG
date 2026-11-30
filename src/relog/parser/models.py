"""Data models for AST parsing and extracted structural source metadata."""

from dataclasses import dataclass, field


@dataclass
class ParseError:
    """Error encountered during file reading or AST parsing."""

    file: str
    line: int | None = None
    column: int | None = None
    message: str = ""


@dataclass
class CallInfo:
    """Information extracted from an AST Call node."""

    call_name: str
    line_start: int
    line_end: int
    args_count: int
    kwargs: dict[str, str] = field(default_factory=dict)
    first_arg_str: str | None = None


@dataclass
class HandlerInfo:
    """Information extracted from an AST ExceptHandler node."""

    line_start: int
    line_end: int
    exc_type_name: str | None
    exc_var_name: str | None
    has_pass: bool = False
    has_return: bool = False
    returns_fallback: bool = False
    fallback_literal_repr: str | None = None
    has_raise: bool = False
    is_reraise: bool = False
    calls: list[CallInfo] = field(default_factory=list)
    logging_calls: list[CallInfo] = field(default_factory=list)
    raw_snippet: str = ""


@dataclass
class TryBlockInfo:
    """Information extracted from an AST Try node."""

    line_start: int
    line_end: int
    handlers: list[HandlerInfo] = field(default_factory=list)
    calls_in_body: list[CallInfo] = field(default_factory=list)
    function_name: str | None = None


@dataclass
class FunctionInfo:
    """Information extracted from a function or async function definition."""

    name: str
    is_async: bool
    line_start: int
    line_end: int
    try_blocks: list[TryBlockInfo] = field(default_factory=list)
    calls: list[CallInfo] = field(default_factory=list)


@dataclass
class ParsedModule:
    """Structural metadata extracted from a parsed Python source file."""

    file_path: str
    functions: list[FunctionInfo] = field(default_factory=list)
    try_blocks: list[TryBlockInfo] = field(default_factory=list)
    calls: list[CallInfo] = field(default_factory=list)
    parse_error: ParseError | None = None
    raw_lines: list[str] = field(default_factory=list)

