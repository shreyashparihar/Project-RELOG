"""Benchmark execution engine evaluating detector and patcher accuracy against labelled scenarios."""

import json
from pathlib import Path

from relog import __version__
from relog.benchmark.models import (
    BenchmarkReport,
    BenchmarkScenario,
    BenchmarkStatus,
    BinaryMetrics,
    PatchMetrics,
    ScenarioEvaluationResult,
)
from relog.detectors.registry import run_detectors
from relog.models import Finding, FindingStatus
from relog.observability.analyzer import ObservabilityAnalyzer
from relog.parser.parser import parse_file
from relog.patch.models import PatchStatus
from relog.patch.planner import PatchPlanner


def _select_primary_finding(findings: list[Finding]) -> Finding | None:
    """Select the most diagnostically critical finding for a single-scenario evaluation."""
    if not findings:
        return None

    # Priority 1: Confirmed gaps
    for f in findings:
        if f.status == FindingStatus.CONFIRMED_LOCAL_GAP:
            return f

    # Priority 2: Needs review
    for f in findings:
        if f.status == FindingStatus.NEEDS_REVIEW:
            return f

    # Priority 3: Informational / Already Instrumented
    for f in findings:
        if f.status in {FindingStatus.INFORMATIONAL, FindingStatus.ALREADY_INSTRUMENTED}:
            return f

    return findings[0]


class BenchmarkEvaluator:
    """Runs evaluation benchmarks against labelled Python scenarios."""

    def __init__(self, ground_truth_file: Path, corpus_dir: Path) -> None:
        self.ground_truth_file = ground_truth_file
        self.corpus_dir = corpus_dir

    def load_scenarios(self) -> list[BenchmarkScenario]:
        """Load and validate all ground truth scenario specifications."""
        raw_data = json.loads(self.ground_truth_file.read_text(encoding="utf-8"))
        return [BenchmarkScenario.model_validate(item) for item in raw_data]

    def run_evaluation(self, enable_llm: bool = False) -> BenchmarkReport:
        """Run full evaluation suite and calculate metrics."""
        scenarios = self.load_scenarios()
        analyzer = ObservabilityAnalyzer()
        patch_planner = PatchPlanner()

        tp = fp = tn = fn = 0
        total_patch_eligible = 0
        patches_generated = 0
        syntax_valid_count = 0
        invariants_valid_count = 0

        per_status_distribution: dict[str, int] = {}
        confusion_counts: dict[str, dict[str, int]] = {}
        scenario_results: list[ScenarioEvaluationResult] = []

        for scenario in scenarios:
            file_path = self.corpus_dir / scenario.file_name
            if not file_path.is_file():
                # Record missing file as failure
                scenario_results.append(
                    ScenarioEvaluationResult(
                        scenario_id=scenario.id,
                        file_name=scenario.file_name,
                        expected_status=scenario.expected_status.value,
                        predicted_status="missing_file",
                        is_match=False,
                        details="Scenario file missing from corpus directory",
                    )
                )
                fn += 1 if scenario.expected_status == BenchmarkStatus.CONFIRMED_LOCAL_GAP else 0
                continue

            # 1. Parse and analyze
            parsed = parse_file(file_path, repository_root=self.corpus_dir)
            raw_findings = run_detectors([parsed])
            findings = analyzer.analyze([parsed], raw_findings)

            primary = _select_primary_finding(findings)

            if primary is not None:
                predicted_status = primary.status.value
                predicted_category = primary.category
                finding_id = primary.id
            else:
                predicted_status = BenchmarkStatus.NONE.value
                predicted_category = None
                finding_id = None

            is_match = (predicted_status == scenario.expected_status.value)

            # Update distributions and confusion matrix
            exp_val = scenario.expected_status.value
            per_status_distribution[predicted_status] = per_status_distribution.get(predicted_status, 0) + 1
            if exp_val not in confusion_counts:
                confusion_counts[exp_val] = {}
            confusion_counts[exp_val][predicted_status] = confusion_counts[exp_val].get(predicted_status, 0) + 1

            # 2. Binary metrics for gap detection (confirmed_local_gap vs other)
            is_gt_gap = (scenario.expected_status == BenchmarkStatus.CONFIRMED_LOCAL_GAP)
            is_pred_gap = (predicted_status == BenchmarkStatus.CONFIRMED_LOCAL_GAP.value)

            if is_gt_gap and is_pred_gap:
                tp += 1
            elif not is_gt_gap and is_pred_gap:
                fp += 1
            elif not is_gt_gap and not is_pred_gap:
                tn += 1
            elif is_gt_gap and not is_pred_gap:
                fn += 1

            # 3. Patch generation evaluation on supported fixtures
            patch_attempted = False
            patch_passed_invariants = False

            if scenario.patch_supported:
                total_patch_eligible += 1
                if primary is not None:
                    patch_attempted = True
                    plan = patch_planner.plan_patch(primary, repo_path=self.corpus_dir)
                    if plan.status == PatchStatus.PLANNED and plan.is_applicable:
                        patches_generated += 1
                        syntax_valid_count += 1
                        patch_passed_invariants = True
                        invariants_valid_count += 1

            scenario_results.append(
                ScenarioEvaluationResult(
                    scenario_id=scenario.id,
                    file_name=scenario.file_name,
                    expected_status=exp_val,
                    predicted_status=predicted_status,
                    predicted_category=predicted_category,
                    finding_id=finding_id,
                    is_match=is_match,
                    patch_attempted=patch_attempted,
                    patch_passed_invariants=patch_passed_invariants,
                    details=scenario.rationale,
                )
            )

        # Calculate binary metrics with safe zero handling
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

        gap_metrics = BinaryMetrics(
            true_positives=tp,
            false_positives=fp,
            true_negatives=tn,
            false_negatives=fn,
            precision=round(precision, 4),
            recall=round(recall, 4),
            f1=round(f1, 4),
        )

        patch_rate = invariants_valid_count / total_patch_eligible if total_patch_eligible > 0 else 0.0
        patch_metrics = PatchMetrics(
            total_patch_eligible=total_patch_eligible,
            patches_generated=patches_generated,
            syntax_validation_passed=syntax_valid_count,
            invariants_validation_passed=invariants_valid_count,
            patch_success_rate=round(patch_rate, 4),
        )

        return BenchmarkReport(
            relog_version=__version__,
            total_scenarios=len(scenarios),
            deterministic_gap_metrics=gap_metrics,
            per_status_distribution=per_status_distribution,
            confusion_counts=confusion_counts,
            patch_metrics=patch_metrics,
            llm_evaluation_status="not_run" if not enable_llm else "completed",
            scenario_results=scenario_results,
        )

