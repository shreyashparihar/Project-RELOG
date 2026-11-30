"""Tests for Phase 4 observability and error-propagation analysis."""

from pathlib import Path

from relog.detectors.registry import run_detectors
from relog.models import FindingStatus
from relog.observability.analyzer import ObservabilityAnalyzer
from relog.parser.parser import parse_file, parse_source

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "sample_repo"


def test_logger_assignment_detection() -> None:
    """Recognize logger variables assigned via logging.getLogger(__name__)."""
    source = """
import logging
logger = logging.getLogger(__name__)
log = logging.getLogger("custom")
x = "logger"
"""
    parsed = parse_source(source, "test_loggers.py")
    analyzer = ObservabilityAnalyzer()
    ctx = analyzer.build_module_context(parsed)

    logger_names = [d.variable_name for d in ctx.logger_definitions]
    assert "logger" in logger_names
    assert "log" in logger_names
    assert "x" not in logger_names


def test_distinguish_logger_call_from_string() -> None:
    """Ensure a string containing the word 'logger' is not mistaken for a logger call."""
    source = """
def say_something():
    message = "logger.exception occurred here"
    print(message)
"""
    parsed = parse_source(source, "test_string.py")
    analyzer = ObservabilityAnalyzer()
    ctx = analyzer.build_module_context(parsed)
    assert len(ctx.logger_definitions) == 0


def test_app_exception_handler_detection() -> None:
    """Recognize FastAPI @app.exception_handler decorators and whether they log."""
    source = """
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import logging

app = FastAPI()
logger = logging.getLogger(__name__)

@app.exception_handler(Exception)
async def global_handler(request: Request, exc: Exception):
    logger.exception("Global failure captured")
    return JSONResponse(status_code=500, content={"error": "internal"})
"""
    parsed = parse_source(source, "app_sample.py")
    analyzer = ObservabilityAnalyzer()
    ctx = analyzer.build_module_context(parsed)

    assert len(ctx.app_exception_handlers) == 1
    h = ctx.app_exception_handlers[0]
    assert h.function_name == "global_handler"
    assert h.handled_exception == "Exception"
    assert h.has_logging is True


def test_same_file_propagation_captured_by_caller() -> None:
    """When a caller catches and logs an unhandled exception, reclassify to already_instrumented."""
    source = """
import logging
logger = logging.getLogger(__name__)

def callee_operation():
    try:
        compute()
    except ValueError:
        raise

def caller_workflow():
    try:
        callee_operation()
    except Exception:
        logger.exception("caller_workflow caught error")
"""
    parsed = parse_source(source, "propagation.py")
    raw_findings = run_detectors([parsed])

    analyzer = ObservabilityAnalyzer()
    refined = analyzer.analyze([parsed], raw_findings)

    # Find the finding for callee_operation
    callee_findings = [f for f in refined if f.function == "callee_operation"]
    assert len(callee_findings) == 1
    f = callee_findings[0]
    # Reclassified because caller_workflow encloses callee_operation in try/except with logging
    assert f.status == FindingStatus.ALREADY_INSTRUMENTED
    assert f.category == "propagated_and_instrumented"
    assert "captured_by_caller" in f.evidence
    assert f.evidence["captured_by_caller"]["caller_function"] == "caller_workflow"


def test_swallowed_exception_cannot_propagate() -> None:
    """Swallowed exceptions cannot propagate, so they remain confirmed_local_gap."""
    source = """
import logging
logger = logging.getLogger(__name__)

def callee_swallowed():
    try:
        do_work()
    except Exception:
        return None

def caller_workflow():
    try:
        callee_swallowed()
    except Exception:
        logger.exception("Will never be triggered because callee swallowed")
"""
    parsed = parse_source(source, "swallowed_prop.py")
    raw_findings = run_detectors([parsed])

    analyzer = ObservabilityAnalyzer()
    refined = analyzer.analyze([parsed], raw_findings)

    callee_findings = [f for f in refined if f.function == "callee_swallowed"]
    assert len(callee_findings) == 1
    f = callee_findings[0]
    # Still confirmed_local_gap because return None swallows the error locally!
    assert f.status == FindingStatus.CONFIRMED_LOCAL_GAP
    assert f.evidence.get("propagation_blocked") is True


def test_honest_telemetry_disclaimer_added() -> None:
    """Findings must clearly state that local absence does not prove absence of global telemetry."""
    parsed = parse_file(FIXTURES_DIR / "swallowed_pass.py")
    raw_findings = run_detectors([parsed])

    analyzer = ObservabilityAnalyzer()
    refined = analyzer.analyze([parsed], raw_findings)

    assert len(refined) > 0
    f = refined[0]
    assert any("framework middleware" in limit or "distributed tracing" in limit for limit in f.limitations)
