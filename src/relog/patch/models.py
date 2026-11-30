"""Pydantic data schemas for patch planning, generation, and safe application."""

import hashlib
from enum import StrEnum

from pydantic import BaseModel, Field

from relog.safety.models import ValidationReport


class PatchStatus(StrEnum):
    """Lifecycle status of a generated patch."""

    PLANNED = "planned"
    APPLIED = "applied"
    REFUSED = "refused"
    CONFLICT = "conflict"


class PatchPlan(BaseModel):
    """Detailed metadata and unified diff for an instrumentation patch."""

    finding_id: str = Field(..., description="ID of the finding targeted by this patch.")
    target_file: str = Field(..., description="Repository-relative path of the target file.")
    line_number: int = Field(..., description="Line number of the target exception handler.")
    original_source_hash: str = Field(
        ...,
        description="SHA-256 hash of the target file content before patch generation.",
    )
    diff: str = Field(
        default="",
        description="Unified diff representing proposed instrumentation changes.",
    )
    status: PatchStatus = Field(
        default=PatchStatus.PLANNED,
        description="Current state of the patch plan.",
    )
    is_applicable: bool = Field(
        default=False,
        description="Whether the patch passed all safety checks and is eligible for application.",
    )
    logger_introduced: bool = Field(
        default=False,
        description="Whether a module-level logger declaration was inserted.",
    )
    refusal_reason: str | None = Field(
        default=None,
        description="Explanation if patch generation or application was refused.",
    )
    manual_recommendation: str | None = Field(
        default=None,
        description="Actionable advice when automated patch is not safe or supported.",
    )
    original_content: str = Field(
        default="",
        repr=False,
        description="Complete original file content for diff comparison.",
    )
    modified_content: str = Field(
        default="",
        repr=False,
        description="Complete transformed source content.",
    )
    validation_report: ValidationReport | None = Field(
        default=None,
        description="Structured verification report assessing safety and invariant checks.",
    )

    @classmethod
    def compute_hash(cls, content: str) -> str:
        """Compute SHA-256 hash of a string content."""
        return hashlib.sha256(content.encode("utf-8")).hexdigest()
