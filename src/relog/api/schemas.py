"""Pydantic schemas for the Relog REST API."""

from datetime import datetime

from pydantic import BaseModel, Field

from relog.models import ScanReport, ScanSummary
from relog.patch import PatchStatus


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "healthy"
    version: str
    workspace_root: str


class ScanCreateRequest(BaseModel):
    """Request payload to initiate a repository scan."""

    repo_path: str = Field(
        ...,
        description="Path to the repository to audit, relative to the configured workspace root.",
        examples=["examples/sample_fastapi_app"],
    )
    enable_llm: bool = Field(
        default=False,
        description=(
            "Explicit opt-in to LLM diagnostic evaluation. "
            "Bounded source snippets around candidate findings may be transmitted "
            "to the configured LLM provider."
        ),
    )


class ScanSummaryResponse(BaseModel):
    """Summary response for an initiated scan."""

    scan_id: str
    status: str = "completed"
    created_at: datetime
    repository_root: str
    summary: ScanSummary
    findings_count: int


class ScanDetailResponse(BaseModel):
    """Detailed response for a completed scan."""

    scan_id: str
    status: str = "completed"
    created_at: datetime
    repository_root: str
    report: ScanReport


class PatchProposalResponse(BaseModel):
    """Response containing a dry-run patch proposal."""

    scan_id: str
    finding_id: str
    status: PatchStatus
    diff: str | None = None
    target_file: str | None = None
    line_number: int | None = None
    logger_introduced: bool = False
    refusal_reason: str | None = None
    manual_recommendation: str | None = None
    validation_passed: bool = True
