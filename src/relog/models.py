"""Core domain and data contract models for Relog."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from relog.scanner.models import ScanInventory, ScannedFile, SkippedFile


class FindingStatus(StrEnum):
    """Classification status for a diagnostic finding."""

    CONFIRMED_LOCAL_GAP = "confirmed_local_gap"
    NEEDS_REVIEW = "needs_review"
    INFORMATIONAL = "informational"
    ALREADY_INSTRUMENTED = "already_instrumented"


class Severity(StrEnum):
    """Severity level of a finding."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AnalysisSource(StrEnum):
    """Source that identified or evaluated the finding."""

    STATIC = "static"
    LLM = "llm"
    HYBRID = "hybrid"


class LLMStatus(StrEnum):
    """Operational status of the optional LLM reasoning stage."""

    NOT_REQUESTED = "not_requested"
    COMPLETED = "completed"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class Finding(BaseModel):
    """Diagnostic readiness finding identified in analyzed source code."""

    id: str = Field(..., description="Stable identifier for the finding within a scan report.")
    file: str = Field(..., description="Repository-relative file path.")
    line_start: int = Field(..., description="Starting source line number (1-based).")
    line_end: int | None = Field(default=None, description="Ending source line number.")
    function: str | None = Field(default=None, description="Enclosing function or method name.")
    category: str = Field(..., description="Finding category identifier.")
    severity: Severity = Field(default=Severity.MEDIUM, description="Assessed severity level.")
    status: FindingStatus = Field(
        default=FindingStatus.NEEDS_REVIEW,
        description="Confidence and telemetry status of the finding.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Numeric confidence score between 0.0 and 1.0.",
    )
    evidence: dict[str, Any] = Field(
        default_factory=dict,
        description="Concrete AST or static source evidence backing the finding.",
    )
    explanation: str = Field(..., description="Explanation of why this candidate finding matters.")
    recommendation: str = Field(..., description="Safe and actionable recommended next step.")
    analysis_source: AnalysisSource = Field(
        default=AnalysisSource.STATIC,
        description="Origin of the analysis.",
    )
    limitations: list[str] = Field(
        default_factory=list,
        description="Known analysis caveats or uncertainties.",
    )
    suggested_patch: str | None = Field(
        default=None,
        description="Unified diff or patch reference if generated.",
    )
    llm_assessment: dict[str, Any] | None = Field(
        default=None,
        description="Optional structured assessment from an LLM.",
    )


class ScanSummary(BaseModel):
    """Summary metrics of a repository scan."""

    total_files_discovered: int = Field(default=0)
    total_files_scanned: int = Field(default=0)
    total_files_skipped: int = Field(default=0)
    total_parse_failures: int = Field(default=0)
    findings_by_status: dict[str, int] = Field(default_factory=dict)
    findings_by_severity: dict[str, int] = Field(default_factory=dict)


class ScanReport(BaseModel):
    """Complete serialized scan report structure."""

    relog_version: str = Field(..., description="Relog version that produced this report.")
    repository_root: str = Field(..., description="Sanitized relative or base repository path.")
    scan_timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp when the scan took place.",
    )
    summary: ScanSummary = Field(default_factory=ScanSummary)
    findings: list[Finding] = Field(default_factory=list)
    llm_enabled: bool = Field(default=False)
    llm_status: LLMStatus = Field(default=LLMStatus.NOT_REQUESTED)
    scan_limitations: list[str] = Field(default_factory=list)


__all__ = [
    "AnalysisSource",
    "Finding",
    "FindingStatus",
    "LLMStatus",
    "ScanInventory",
    "ScanReport",
    "ScanSummary",
    "ScannedFile",
    "Severity",
    "SkippedFile",
]
