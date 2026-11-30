"""Conservative sensitive data and secret leakage inspection for log statements."""

import ast
import re

SUSPICIOUS_IDENTIFIERS = {
    "password",
    "passwd",
    "pwd",
    "token",
    "secret",
    "api_key",
    "apikey",
    "auth",
    "authorization",
    "credential",
    "credentials",
    "session",
    "session_id",
    "private_key",
    "bearer",
}

SUSPICIOUS_ATTRIBUTES = {
    "body",
    "content",
    "data",
    "raw_data",
    "payload",
    "__dict__",
}

SUSPICIOUS_CALLS = {
    "vars",
    "locals",
    "globals",
}

CREDENTIAL_LITERAL_PATTERNS = [
    re.compile(r"\bsk-[a-zA-Z0-9_\-]{20,}\b"),
    re.compile(r"""(?i)\bbearer\s+[a-zA-Z0-9_\-\.]{20,}\b"""),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
]


def _is_suspicious_name(name: str) -> bool:
    """Check if identifier name suggests secret, token, or credential data."""
    lowered = name.lower()
    return any(sus in lowered for sus in SUSPICIOUS_IDENTIFIERS)


def inspect_call_for_secrets(call: ast.Call) -> tuple[bool, str | None]:
    """Check an AST Call node for credential literals, sensitive variables, or f-string interpolation."""
    # Check all argument expressions
    for arg in list(call.args) + [kw.value for kw in call.keywords]:
        # 1. Direct string literals
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            for pattern in CREDENTIAL_LITERAL_PATTERNS:
                if pattern.search(arg.value):
                    return False, f"Log statement contains credential literal matching pattern: {pattern.pattern}"

        # 2. Formatted f-strings (ast.JoinedStr)
        elif isinstance(arg, ast.JoinedStr):
            for part in arg.values:
                if isinstance(part, ast.FormattedValue):
                    sub_expr = part.value

                    # Check direct variable interpolation: f"{password}"
                    if isinstance(sub_expr, ast.Name):
                        if _is_suspicious_name(sub_expr.id):
                            return (
                                False,
                                f"Log statement interpolates sensitive variable '{sub_expr.id}'",
                            )

                    # Check attribute access: f"{request.body}" or f"{user.password}"
                    elif isinstance(sub_expr, ast.Attribute):
                        attr_name = sub_expr.attr.lower()
                        if attr_name in SUSPICIOUS_ATTRIBUTES or _is_suspicious_name(attr_name):
                            return (
                                False,
                                f"Log statement interpolates sensitive attribute '{sub_expr.attr}'",
                            )

                    # Check introspection calls: f"{vars(user)}"
                    elif isinstance(sub_expr, ast.Call):
                        if isinstance(sub_expr.func, ast.Name):
                            if sub_expr.func.id in SUSPICIOUS_CALLS:
                                return (
                                    False,
                                    f"Log statement interpolates object reflection call '{sub_expr.func.id}()'",
                                )

        # 3. Direct variable references in arguments: logger.error(request.body)
        elif isinstance(arg, ast.Attribute):
            if arg.attr.lower() in SUSPICIOUS_ATTRIBUTES or _is_suspicious_name(arg.attr):
                return False, f"Log statement passes sensitive attribute '{arg.attr}'"

        elif isinstance(arg, ast.Name):
            if _is_suspicious_name(arg.id):
                return False, f"Log statement passes sensitive variable '{arg.id}'"

    return True, None


def inspect_source_for_sensitive_logging(source_code: str) -> tuple[bool, str | None]:
    """Parse source and verify all logger calls satisfy sensitive-data safety rules."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError as err:
        return False, f"Failed to parse source: {err}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            # Check if this is a logger call
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id in {"logger", "logging", "log"}
            ):
                is_safe, reason = inspect_call_for_secrets(node)
                if not is_safe:
                    return False, reason

    return True, None
