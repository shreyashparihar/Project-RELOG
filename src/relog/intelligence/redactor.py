"""Secret and credential redaction for code snippets prior to LLM transmission."""

import re

SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # API key variable assignments
    (
        re.compile(r"""(?i)(api[_-]?key|apikey|auth[_-]?token|access[_-]?token|secret[_-]?key|password|passwd|private[_-]?key)\s*[:=]\s*["']([^"']+)["']"""),
        r'\1 = "[REDACTED_SECRET]"',
    ),
    # OpenAI style keys (sk-...)
    (
        re.compile(r"\bsk-[a-zA-Z0-9_\-]{20,}\b"),
        "[REDACTED_API_KEY]",
    ),
    # Bearer tokens
    (
        re.compile(r"""(?i)bearer\s+[a-zA-Z0-9_\-\.]{20,}"""),
        "Bearer [REDACTED_TOKEN]",
    ),
    # AWS access key patterns
    (
        re.compile(r"\b(AKIA[0-9A-Z]{16})\b"),
        "[REDACTED_AWS_KEY]",
    ),
    # Generic hex/base64 long secrets
    (
        re.compile(r"""(?i)(secret|token)\s*[:=]\s*["'][a-zA-Z0-9_\-]{32,}["']"""),
        r'\1 = "[REDACTED_SECRET]"',
    ),
]


def redact_secrets(text: str) -> str:
    """Sanitize source text by redacting common secret and credential patterns."""
    redacted = text
    for pattern, replacement in SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted

