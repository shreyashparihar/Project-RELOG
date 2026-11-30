"""Tests for Relog FastAPI REST API wrapper and endpoints."""

from pathlib import Path

from starlette.testclient import TestClient

import relog
from relog.api.app import app
from relog.api.routes import set_scan_service
from relog.api.service import ScanRecord, ScanService, ScanStore
from relog.models import ScanReport, ScanSummary


def test_dashboard_home_endpoint() -> None:
    """Verify GET / returns the Web Dashboard HTML page."""
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")
    assert "Relog — Diagnostic Readiness Dashboard" in response.text
    assert "Target Repository Audit" in response.text


def test_health_endpoint() -> None:
    """Verify /health returns operational status and version."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["version"] == relog.__version__
    assert "workspace_root" in data


def test_create_scan_valid_repository(tmp_path: Path) -> None:
    """Verify /scans executes scan against contained workspace repository."""
    # Setup test workspace
    workspace_root = tmp_path / "workspace"
    workspace_root.mkdir()
    repo_dir = workspace_root / "my_app"
    repo_dir.mkdir()
    (repo_dir / "service.py").write_text(
        "def run():\n"
        "    try:\n"
        "        pass\n"
        "    except ValueError:\n"
        "        pass\n"
    )

    service = ScanService(workspace_root=workspace_root)
    set_scan_service(service)
    client = TestClient(app)

    response = client.post("/scans", json={"repo_path": "my_app"})
    assert response.status_code == 201
    data = response.json()
    assert "scan_id" in data
    assert data["status"] == "completed"
    assert data["findings_count"] == 1
    assert data["summary"]["findings_by_status"]["confirmed_local_gap"] == 1


def test_create_scan_path_traversal_rejection(tmp_path: Path) -> None:
    """Verify /scans rejects paths escaping the workspace root with 400 Bad Request."""
    workspace_root = tmp_path / "workspace"
    workspace_root.mkdir()

    service = ScanService(workspace_root=workspace_root)
    set_scan_service(service)
    client = TestClient(app)

    # Attempt directory traversal out of workspace
    response = client.post("/scans", json={"repo_path": "../../escaped_path"})
    assert response.status_code == 400
    assert "escapes workspace root" in response.json()["detail"].lower()


def test_create_scan_nonexistent_repository(tmp_path: Path) -> None:
    """Verify /scans returns 404 when requested repository subpath does not exist."""
    workspace_root = tmp_path / "workspace"
    workspace_root.mkdir()

    service = ScanService(workspace_root=workspace_root)
    set_scan_service(service)
    client = TestClient(app)

    response = client.post("/scans", json={"repo_path": "missing_directory"})
    assert response.status_code == 404
    assert "does not exist" in response.json()["detail"].lower()


def test_get_scan_and_findings_filtering(tmp_path: Path) -> None:
    """Verify retrieving scan details and querying findings with status filters."""
    # Use the sample FastAPI app
    workspace_root = Path.cwd()
    service = ScanService(workspace_root=workspace_root)
    set_scan_service(service)
    client = TestClient(app)

    # 1. Run scan
    scan_resp = client.post(
        "/scans",
        json={"repo_path": "examples/sample_fastapi_app"},
    )
    assert scan_resp.status_code == 201
    scan_id = scan_resp.json()["scan_id"]

    # 2. Get full scan detail
    detail_resp = client.get(f"/scans/{scan_id}")
    assert detail_resp.status_code == 200
    detail_data = detail_resp.json()
    assert detail_data["scan_id"] == scan_id
    assert len(detail_data["report"]["findings"]) == 4

    # 3. List all findings
    findings_resp = client.get(f"/scans/{scan_id}/findings")
    assert findings_resp.status_code == 200
    findings = findings_resp.json()
    assert len(findings) == 4

    # 4. Filter findings by status
    filtered_resp = client.get(f"/scans/{scan_id}/findings?status=confirmed_local_gap")
    assert filtered_resp.status_code == 200
    filtered = filtered_resp.json()
    assert len(filtered) == 1
    assert filtered[0]["id"] == "RL-001"
    assert filtered[0]["status"] == "confirmed_local_gap"


def test_patch_proposal_dry_run_endpoint() -> None:
    """Verify /scans/{scan_id}/patches/{finding_id} generates dry-run diffs."""
    workspace_root = Path.cwd()
    service = ScanService(workspace_root=workspace_root)
    set_scan_service(service)
    client = TestClient(app)

    # Create scan on sample app
    scan_resp = client.post(
        "/scans",
        json={"repo_path": "examples/sample_fastapi_app"},
    )
    scan_id = scan_resp.json()["scan_id"]

    # Request dry-run patch proposal for RL-001 (confirmed local gap)
    patch_resp = client.post(f"/scans/{scan_id}/patches/RL-001")
    assert patch_resp.status_code == 200
    patch_data = patch_resp.json()
    assert patch_data["status"] == "planned"
    assert patch_data["diff"] is not None
    assert "+        logger.exception(" in patch_data["diff"]
    assert patch_data["validation_passed"] is True

    # Request patch proposal for RL-002 (already instrumented -> refused)
    refused_resp = client.post(f"/scans/{scan_id}/patches/RL-002")
    assert refused_resp.status_code == 200
    refused_data = refused_resp.json()
    assert refused_data["status"] == "refused"
    assert refused_data["diff"] is None
    assert refused_data["manual_recommendation"] is not None


def test_no_arbitrary_patch_application_endpoint() -> None:
    """Verify that automated patch application endpoints are NOT exposed in API v1."""
    client = TestClient(app)
    # Attempting to POST /apply or PUT /apply should return 404 Not Found
    resp1 = client.post("/scans/scan_123/patches/RL-001/apply")
    assert resp1.status_code in (404, 405)

    resp2 = client.post("/apply")
    assert resp2.status_code in (404, 405)


def test_bounded_scan_store_eviction(tmp_path: Path) -> None:
    """Verify that ScanStore evicts oldest records when capacity is reached."""
    from datetime import UTC, datetime

    store = ScanStore(max_capacity=2)
    dummy_report = ScanReport(
        relog_version="0.1.0",
        repository_root="test",
        summary=ScanSummary(
            total_files_discovered=1,
            total_files_scanned=1,
            total_files_skipped=0,
            total_parse_failures=0,
            findings_by_status={},
            findings_by_severity={},
        ),
    )

    r1 = ScanRecord("scan_1", tmp_path, dummy_report, datetime.now(UTC))
    r2 = ScanRecord("scan_2", tmp_path, dummy_report, datetime.now(UTC))
    r3 = ScanRecord("scan_3", tmp_path, dummy_report, datetime.now(UTC))

    store.add(r1)
    store.add(r2)
    assert store.get("scan_1") is not None
    assert store.get("scan_2") is not None

    # Adding third record should evict scan_1
    store.add(r3)
    assert store.get("scan_1") is None
    assert store.get("scan_2") is not None
    assert store.get("scan_3") is not None
