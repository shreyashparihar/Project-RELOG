"""Models for safety checks, validation pipelines, and containment enforcement."""

from enum import StrEnum

from pydantic import BaseModel, Field


class CheckStatus(StrEnum):
    """Status of an individual safety or validation check."""

    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    NOT_APPLICABLE = "not_applicable"


class CheckResult(BaseModel):
    """Result of an individual safety check."""

    name: str = Field(..., description="Descriptive name of the safety or validation check.")
    status: CheckStatus = Field(..., description="Evaluation outcome of the check.")
    message: str = Field(default="", description="Details, errors, or skip rationale.")


class ValidationReport(BaseModel):
    """Structured report aggregating all safety, AST, lint, and containment checks."""

    checks: list[CheckResult] = Field(
        default_factory=list,
        description="List of all executed, skipped, or failed checks.",
    )
    is_valid: bool = Field(
        default=True,
        description="Whether all mandatory safety checks passed without failures.",
    )
    disclaimer: str = Field(
        default=(
            "Syntax, AST, and linter validation does not prove runtime correctness or absence of bugs. "
            "Human inspection and domain-specific verification remain mandatory."
        ),
        description="Explicit honesty disclaimer regarding verification limits.",
    )

