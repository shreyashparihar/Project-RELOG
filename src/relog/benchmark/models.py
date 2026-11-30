"""Data models for benchmark scenarios, ground truth labels, and evaluation metrics."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class BenchmarkStatus(StrEnum):
    """Normalized status categories for benchmark evaluation."""

    CONFIRMED_LOCAL_GAP = "confirmed_local_gap"
    NEEDS_REVIEW = "needs_review"
    ALREADY_INSTRUMENTED = "already_instrumented"
    INFORMATIONAL = "informational"
    NONE = "none"


class BenchmarkScenario(BaseModel):
    """Ground truth specification for a single benchmark corpus scenario."""

    id: str = Field(..., description="Unique benchmark scenario identifier (e.g. BM-001).")
    file_name: str = Field(..., description="Name of the scenario file in the corpus.")
    expected_status: BenchmarkStatus = Field(
        ...,
        description="Ground truth expectation for the primary finding status.",
    )
    expected_category: str | None = Field(
        default=None,
        description="Expected finding category if a finding is expected.",
    )
    rationale: str = Field(..., description="Human-curated explanation of the ground truth label.")
    patch_supported: bool = Field(
        default=False,
        description="Whether this scenario qualifies for automated safe patch generation.",
    )


class BinaryMetrics(BaseModel):
    """Binary classification metrics for gap detection (confirmed_local_gap vs other)."""

    true_positives: int = Field(default=0)
    false_positives: int = Field(default=0)
    true_negatives: int = Field(default=0)
    false_negatives: int = Field(default=0)
    precision: float = Field(default=0.0)
    recall: float = Field(default=0.0)
    f1: float = Field(default=0.0)


class PatchMetrics(BaseModel):
    """Metrics assessing automated patch generation, syntax validity, and invariants."""

    total_patch_eligible: int = Field(default=0)
    patches_generated: int = Field(default=0)
    syntax_validation_passed: int = Field(default=0)
    invariants_validation_passed: int = Field(default=0)
    patch_success_rate: float = Field(default=0.0)


class ScenarioEvaluationResult(BaseModel):
    """Evaluation result for an individual scenario."""

    scenario_id: str
    file_name: str
    expected_status: str
    predicted_status: str
    is_match: bool
    predicted_category: str | None = None
    finding_id: str | None = None
    patch_attempted: bool = False
    patch_passed_invariants: bool = False
    details: str = ""


class BenchmarkReport(BaseModel):
    """Complete evaluation report measuring deterministic and hybrid analyzer accuracy."""

    relog_version: str
    benchmark_version: str = "1.0.0"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    total_scenarios: int = Field(default=0)
    deterministic_gap_metrics: BinaryMetrics = Field(default_factory=BinaryMetrics)
    per_status_distribution: dict[str, int] = Field(default_factory=dict)
    confusion_counts: dict[str, dict[str, int]] = Field(default_factory=dict)
    patch_metrics: PatchMetrics = Field(default_factory=PatchMetrics)
    llm_evaluation_status: str = Field(
        default="not_run",
        description="Status of LLM evaluation baseline (not_run if no API key).",
    )
    llm_model: str | None = None
    scenario_results: list[ScenarioEvaluationResult] = Field(default_factory=list)
    limitations: list[str] = Field(
        default_factory=lambda: [
            "Benchmark measures isolated unit scenarios and single-file heuristics.",
            "Real-world enterprise telemetry may involve distributed tracing not captured locally.",
        ]
    )
