"""FastAPI router endpoints for Relog diagnostic operations."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse

from relog import __version__
from relog.api.dashboard import get_dashboard_html
from relog.api.schemas import (
    HealthResponse,
    PatchProposalResponse,
    ScanCreateRequest,
    ScanDetailResponse,
    ScanSummaryResponse,
)
from relog.api.service import ScanService
from relog.models import Finding, FindingStatus, Severity

router = APIRouter()

# Shared singleton service instance for default API runtime
_default_service: ScanService | None = None


def get_scan_service() -> ScanService:
    """Dependency provider for ScanService."""
    global _default_service
    if _default_service is None:
        _default_service = ScanService()
    return _default_service


def set_scan_service(service: ScanService) -> None:
    """Override the ScanService instance (used for isolated testing)."""
    global _default_service
    _default_service = service


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard_home() -> HTMLResponse:
    """Serve the Relog interactive Web Dashboard single-page application."""
    return HTMLResponse(content=get_dashboard_html())


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(
    service: Annotated[ScanService, Depends(get_scan_service)],
) -> HealthResponse:
    """Check API operational health and active workspace root."""
    return HealthResponse(
        status="healthy",
        version=__version__,
        workspace_root=str(service.workspace_root),
    )


@router.post(
    "/scans",
    response_model=ScanSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Scans"],
)
def create_scan(
    request: ScanCreateRequest,
    service: Annotated[ScanService, Depends(get_scan_service)],
) -> ScanSummaryResponse:
    """Execute a static diagnostic readiness audit against a workspace repository."""
    try:
        record = service.execute_scan(
            repo_path_str=request.repo_path,
            enable_llm=request.enable_llm,
        )
    except PermissionError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scan execution failed: {err}",
        ) from err

    return ScanSummaryResponse(
        scan_id=record.scan_id,
        status="completed",
        created_at=record.created_at,
        repository_root=str(record.repository_path),
        summary=record.report.summary,
        findings_count=len(record.report.findings),
    )


@router.get(
    "/scans/{scan_id}",
    response_model=ScanDetailResponse,
    tags=["Scans"],
)
def get_scan(
    scan_id: str,
    service: Annotated[ScanService, Depends(get_scan_service)],
) -> ScanDetailResponse:
    """Retrieve full audit report and diagnostic findings for a specific scan."""
    record = service.get_scan(scan_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scan '{scan_id}' not found.",
        )

    return ScanDetailResponse(
        scan_id=record.scan_id,
        status="completed",
        created_at=record.created_at,
        repository_root=str(record.repository_path),
        report=record.report,
    )


@router.get(
    "/scans/{scan_id}/findings",
    response_model=list[Finding],
    tags=["Scans"],
)
def list_scan_findings(
    scan_id: str,
    service: Annotated[ScanService, Depends(get_scan_service)],
    status_filter: Annotated[
        FindingStatus | None,
        Query(alias="status", description="Filter findings by status."),
    ] = None,
    severity_filter: Annotated[
        Severity | None,
        Query(alias="severity", description="Filter findings by severity."),
    ] = None,
    category: Annotated[
        str | None,
        Query(description="Filter findings by category substring."),
    ] = None,
) -> list[Finding]:
    """List diagnostic findings for a scan with optional status, severity, and category filtering."""
    record = service.get_scan(scan_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scan '{scan_id}' not found.",
        )

    findings = record.report.findings
    if status_filter is not None:
        findings = [f for f in findings if f.status == status_filter]
    if severity_filter is not None:
        findings = [f for f in findings if f.severity == severity_filter]
    if category is not None:
        findings = [f for f in findings if category.lower() in f.category.lower()]

    return findings


@router.post(
    "/scans/{scan_id}/patches/{finding_id}",
    response_model=PatchProposalResponse,
    tags=["Patches"],
)
def generate_patch_proposal(
    scan_id: str,
    finding_id: str,
    service: Annotated[ScanService, Depends(get_scan_service)],
) -> PatchProposalResponse:
    """Generate a dry-run LibCST patch proposal for a confirmed diagnostic gap."""
    try:
        return service.generate_dry_run_patch(scan_id=scan_id, finding_id=finding_id)
    except KeyError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate patch proposal: {err}",
        ) from err

