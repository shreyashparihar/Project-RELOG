"""Unit and integration tests for Phase 8 labelled benchmark evaluation."""

import ast
import json
import tempfile
from pathlib import Path

from typer.testing import CliRunner

from relog.benchmark.models import (
    BenchmarkReport,
    BenchmarkScenario,
    BenchmarkStatus,
    BinaryMetrics,
)
from relog.benchmark.reporter import format_markdown_report
from relog.benchmark.runner import BenchmarkEvaluator
from relog.cli import app

runner = CliRunner()


def test_benchmark_models_validation() -> None:
    """Benchmark data contracts validate correctly."""
    scenario = BenchmarkScenario(
        id="BM-TEST",
        file_name="test.py",
        expected_status=BenchmarkStatus.CONFIRMED_LOCAL_GAP,
        rationale="Swallowed with pass",
        patch_supported=True,
    )
    assert scenario.id == "BM-TEST"
    assert scenario.expected_status == BenchmarkStatus.CONFIRMED_LOCAL_GAP

    metrics = BinaryMetrics(
        true_positives=10,
        false_positives=0,
        true_negatives=10,
        false_negatives=0,
        precision=1.0,
        recall=1.0,
        f1=1.0,
    )
    assert metrics.f1 == 1.0


def test_ground_truth_file_validity() -> None:
    """Ensure ground_truth.json exists, contains 40 scenarios, and validates."""
    gt_file = Path("benchmarks/ground_truth.json")
    assert gt_file.is_file(), "Ground truth file benchmarks/ground_truth.json must exist"

    data = json.loads(gt_file.read_text(encoding="utf-8"))
    assert len(data) >= 40, f"Expected at least 40 benchmark scenarios, found {len(data)}"

    scenarios = [BenchmarkScenario.model_validate(item) for item in data]
    assert len(scenarios) >= 40

    scenario_ids = [s.id for s in scenarios]
    assert len(scenario_ids) == len(set(scenario_ids)), "Scenario IDs must be globally unique"


def test_benchmark_corpus_files_exist_and_parse() -> None:
    """Ensure every scenario file in the corpus exists and contains valid Python source."""
    corpus_dir = Path("benchmarks/corpus")
    gt_file = Path("benchmarks/ground_truth.json")
    data = json.loads(gt_file.read_text(encoding="utf-8"))

    for item in data:
        file_name = item["file_name"]
        file_path = corpus_dir / file_name
        assert file_path.is_file(), f"Benchmark scenario file {file_name} is missing from {corpus_dir}"

        code = file_path.read_text(encoding="utf-8")
        # Ensure valid syntax
        ast.parse(code, filename=str(file_path))


def test_benchmark_evaluator_execution() -> None:
    """BenchmarkEvaluator produces accurate metrics across all 40 scenarios."""
    gt_file = Path("benchmarks/ground_truth.json")
    corpus_dir = Path("benchmarks/corpus")

    evaluator = BenchmarkEvaluator(ground_truth_file=gt_file, corpus_dir=corpus_dir)
    report = evaluator.run_evaluation(enable_llm=False)

    assert isinstance(report, BenchmarkReport)
    assert report.total_scenarios >= 40
    assert report.deterministic_gap_metrics.precision > 0.8
    assert report.deterministic_gap_metrics.recall > 0.8
    assert report.deterministic_gap_metrics.f1 > 0.8
    assert report.patch_metrics.patch_success_rate > 0.8
    assert report.llm_evaluation_status == "not_run"


def test_markdown_report_formatting() -> None:
    """format_markdown_report generates valid markdown with all required sections."""
    gt_file = Path("benchmarks/ground_truth.json")
    corpus_dir = Path("benchmarks/corpus")

    evaluator = BenchmarkEvaluator(ground_truth_file=gt_file, corpus_dir=corpus_dir)
    report = evaluator.run_evaluation(enable_llm=False)

    md = format_markdown_report(report)
    assert "# Relog Benchmark Evaluation Report" in md
    assert "Confirmed Gap Detection Performance" in md
    assert "Automated Patch Generation & Invariant Metrics" in md
    assert "Detailed Scenario Results" in md
    assert "Methodological Limitations" in md


def test_cli_benchmark_command() -> None:
    """CLI `relog benchmark` executes evaluation and produces reports."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        json_out = Path(tmp_dir) / "bench.json"
        md_out = Path(tmp_dir) / "bench.md"

        result = runner.invoke(
            app,
            [
                "benchmark",
                "--output-json",
                str(json_out),
                "--output-md",
                str(md_out),
            ],
        )

        assert result.exit_code == 0
        assert "Benchmark Evaluation Summary" in result.output
        assert "Total Scenarios: 40" in result.output
        assert json_out.is_file()
        assert md_out.is_file()

        report_data = json.loads(json_out.read_text(encoding="utf-8"))
        assert report_data["total_scenarios"] == 40
        assert report_data["deterministic_gap_metrics"]["f1"] > 0.8
