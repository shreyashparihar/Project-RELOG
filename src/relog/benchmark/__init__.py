"""Benchmark evaluation and ground-truth testing package."""

from relog.benchmark.models import (
    BenchmarkReport,
    BenchmarkScenario,
    BenchmarkStatus,
    BinaryMetrics,
    PatchMetrics,
    ScenarioEvaluationResult,
)
from relog.benchmark.reporter import (
    format_markdown_report,
    print_console_benchmark_summary,
)
from relog.benchmark.runner import BenchmarkEvaluator

__all__ = [
    "BenchmarkEvaluator",
    "BenchmarkReport",
    "BenchmarkScenario",
    "BenchmarkStatus",
    "BinaryMetrics",
    "PatchMetrics",
    "ScenarioEvaluationResult",
    "format_markdown_report",
    "print_console_benchmark_summary",
]

