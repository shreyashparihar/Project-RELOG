"""Pydantic data schemas for structured LLM diagnostic assessments."""

from enum import StrEnum

from pydantic import BaseModel, Field

from relog.models import Severity


class AssessmentVerdict(StrEnum):
    """Categorical verdict from the LLM assessment."""

    GAP = "gap"
    ALREADY_COVERED = "already_covered"
    UNCERTAIN = "uncertain"
    NOT_A_GAP = "not_a_gap"


class LLMAssessment(BaseModel):
    """Validated schema for an LLM finding review."""

    finding_id: str = Field(..., description="Target finding identifier matching the static finding.")
    assessment: AssessmentVerdict = Field(..., description="Evaluated verdict on whether this is a genuine gap.")
    rationale: str = Field(..., description="Reasoning and explanation for the assessment.")
    missing_diagnostic_context: str | None = Field(
        default=None,
        description="Specific diagnostic context that would be lost if this failure occurs.",
    )
    recommendation: str = Field(..., description="Recommended safe action or telemetry addition.")
    suggested_severity: Severity = Field(
        default=Severity.MEDIUM,
        description="Suggested severity based on operational impact.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Numeric confidence score from 0.0 to 1.0.",
    )
    safety_notes: list[str] = Field(
        default_factory=list,
        description="Privacy and safety considerations regarding potential logging.",
    )

