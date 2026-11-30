"""Tests for AST parsing and structural metadata extraction."""

from pathlib import Path

from relog.parser.parser import parse_file, parse_source

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "sample_repo"


def test_parse_valid_source() -> None:
    """Test AST parsing extracts functions, try blocks, and calls."""
    source = """
def sample_func(x):
    try:
        val = int(x)
        return val
    except ValueError:
        return None
"""
    parsed = parse_source(source, "sample.py")
    assert parsed.parse_error is None
    assert len(parsed.functions) == 1
    assert parsed.functions[0].name == "sample_func"
    assert len(parsed.try_blocks) == 1
    assert len(parsed.try_blocks[0].handlers) == 1
    handler = parsed.try_blocks[0].handlers[0]
    assert handler.exc_type_name == "ValueError"
    assert handler.returns_fallback is True
    assert handler.fallback_literal_repr == "None"


def test_parse_syntax_error_isolation() -> None:
    """Syntax errors should be recorded in parse_error without raising an exception."""
    broken_file = FIXTURES_DIR / "syntax_invalid.py"
    parsed = parse_file(broken_file)
    assert parsed.parse_error is not None
    assert parsed.parse_error.line is not None
    assert "syntax" in parsed.parse_error.message.lower() or "closing" in parsed.parse_error.message.lower() or "expected" in parsed.parse_error.message.lower()


def test_parse_empty_source() -> None:
    """Empty source code produces an empty parsed module with no errors."""
    parsed = parse_source("", "empty.py")
    assert parsed.parse_error is None
    assert len(parsed.functions) == 0
    assert len(parsed.try_blocks) == 0


def test_parse_async_function() -> None:
    """Async functions are correctly identified and extracted."""
    source = """
async def async_handler():
    try:
        await fetch()
    except Exception:
        pass
"""
    parsed = parse_source(source, "async_sample.py")
    assert len(parsed.functions) == 1
    assert parsed.functions[0].name == "async_handler"
    assert parsed.functions[0].is_async is True

