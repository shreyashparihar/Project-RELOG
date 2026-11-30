"""Data models for observability, handler discovery, and error propagation."""

from dataclasses import dataclass, field


@dataclass
class LoggerDefinition:
    """Information about a logger variable defined in a module."""

    variable_name: str
    line: int
    is_standard_logging: bool = True


@dataclass
class AppExceptionHandler:
    """FastAPI or module-level exception handler decorator and body metadata."""

    function_name: str
    handled_exception: str
    line_start: int
    line_end: int
    decorator_repr: str
    has_logging: bool = False


@dataclass
class LocalCallSite:
    """Call to a locally defined function within the same module."""

    caller_func: str
    callee_func: str
    line: int
    is_inside_try: bool = False
    enclosing_handler_has_logging: bool = False


@dataclass
class ModuleObservabilityContext:
    """Observability metadata for a single Python module."""

    file_path: str
    logger_definitions: list[LoggerDefinition] = field(default_factory=list)
    app_exception_handlers: list[AppExceptionHandler] = field(default_factory=list)
    local_calls: list[LocalCallSite] = field(default_factory=list)

