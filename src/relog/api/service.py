"""Service layer executing Relog analysis and managing in-memory scan retention."""

import os
import uuid
from collections import Counter, OrderedDict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from relog import __version__
from relog.api.schemas import PatchProposalResponse
from relog.detectors.registry import run_detectors
from relog.intelligence import LLMEvaluator
from relog.models import LLMStatus, ScanReport, ScanSummary
from relog.observability.analyzer import ObservabilityAnalyzer
from relog.parser.parser import parse_file
from relog.patch import PatchPlanner, PatchStatus
from relog.safety import PathSecurityError, verify_path_containment


@dataclass
class ScanRecord:
    """Internal record representing a stored scan result."""

    scan_id: str
    repository_path: Path
    report: ScanReport
    created_at: datetime


class ScanStore:
    """Bounded in-memory store for scan results with FIFO eviction."""

    def __init__(self, max_capacity: int = 100) -> None:
        self.max_capacity = max_capacity
        self._store: OrderedDict[str, ScanRecord] = OrderedDict()

    def add(self, record: ScanRecord) -> None:
        if len(self._store) >= self.max_capacity:
            self._store.popitem(last=False)
        self._store[record.scan_id] = record

    def get(self, scan_id: str) -> ScanRecord | None:
        return self._store.get(scan_id)

    def list_all(self) -> list[ScanRecord]:
        return list(self._store.values())


class ScanService:
    """High-level service coordinating core engine analysis for the REST API."""

    def __init__(self, workspace_root: Path | None = None, max_capacity: int = 100) -> None:
        if workspace_root is not None:
            self.workspace_root = workspace_root.resolve()
        else:
            env_root = os.environ.get("RELOG_API_WORKSPACE_ROOT")
            self.workspace_root = Path(env_root).resolve() if env_root else Path.cwd().resolve()
        self.store = ScanStore(max_capacity=max_capacity)

    def resolve_and_verify_path(self, target_subpath: str) -> Path:
        """Resolve target subpath and verify containment within the allowed workspace root."""
        candidate = (self.workspace_root / target_subpath).resolve()
        try:
            verified = verify_path_containment(self.workspace_root, candidate)
        except PathSecurityError as err:
            raise PermissionError(
                f"Path traversal rejected: '{target_subpath}' escapes workspace root."
            ) from err

        if not verified.exists():
            raise FileNotFoundError(f"Repository path '{target_subpath}' does not exist.")
        if not verified.is_dir():
            raise ValueError(f"Repository path '{target_subpath}' is not a directory.")

        return verified

    def execute_scan(self, repo_path_str: str, enable_llm: bool = False) -> ScanRecord:
        """Execute a full diagnostic audit using the core engine without duplicating logic."""
        target_dir = self.resolve_and_verify_path(repo_path_str)
        scan_id = f"scan_{uuid.uuid4().hex[:12]}"

        # 1. Repository Inventory
        from relog.scanner.scanner import scan_repository

        inventory = scan_repository(target_dir)

        # 2. AST Parsing
        parsed_modules = []
        parse_failures = 0
        for scanned_file in inventory.scanned_files:
            full_file_path = target_dir / scanned_file.path
            parsed = parse_file(full_file_path, repository_root=target_dir)
            if parsed.parse_error:
                parse_failures += 1
            parsed_modules.append(parsed)

        # 3. Deterministic Detectors
        raw_findings = run_detectors(parsed_modules)

        # 4. Observability and Error-Propagation Analysis
        analyzer = ObservabilityAnalyzer()
        findings = analyzer.analyze(parsed_modules, raw_findings)

        # 5. Optional LLM Reasoning
        llm_status = LLMStatus.NOT_REQUESTED
        scan_limitations = [
            "Deterministic local static AST analysis only.",
            "Cross-file and framework global handlers require manual review.",
        ]

        if enable_llm:
            evaluator = LLMEvaluator()
            if not evaluator.client.is_configured():
                llm_status = LLMStatus.UNAVAILABLE
                scan_limitations.append("LLM reasoning requested but provider API key is not configured.")
            else:
                try:
                    findings, llm_status = evaluator.evaluate_findings(findings, parsed_modules)
                except Exception:
                    llm_status = LLMStatus.FAILED

        # 6. Summaries
        status_counts = Counter(f.status.value for f in findings)
        severity_counts = Counter(f.severity.value for f in findings)

        summary = ScanSummary(
            total_files_discovered=inventory.total_discovered,
            total_files_scanned=inventory.total_scanned,
            total_files_skipped=inventory.total_skipped,
            total_parse_failures=parse_failures,
            findings_by_status=dict(status_counts),
            findings_by_severity=dict(severity_counts),
        )

        scan_report = ScanReport(
            relog_version=__version__,
            repository_root=inventory.repository_root,
            summary=summary,
            findings=findings,
            llm_enabled=enable_llm,
            llm_status=llm_status,
            scan_limitations=scan_limitations,
        )

        record = ScanRecord(
            scan_id=scan_id,
            repository_path=target_dir,
            report=scan_report,
            created_at=datetime.now(UTC),
        )
        self.store.add(record)
        return record

    def get_scan(self, scan_id: str) -> ScanRecord | None:
        """Retrieve a stored scan record by ID."""
        return self.store.get(scan_id)

    def generate_dry_run_patch(self, scan_id: str, finding_id: str) -> PatchProposalResponse:
        """Generate a dry-run LibCST patch for a finding without modifying files."""
        record = self.get_scan(scan_id)
        if record is None:
            raise KeyError(f"Scan '{scan_id}' not found.")

        target_finding = next((f for f in record.report.findings if f.id == finding_id), None)
        if target_finding is None:
            raise KeyError(f"Finding '{finding_id}' not found in scan '{scan_id}'.")

        planner = PatchPlanner()
        plan = planner.plan_patch(target_finding, repo_path=record.repository_path)

        validation_passed = (
            plan.validation_report.is_valid if plan.validation_report else True
        )

        return PatchProposalResponse(
            scan_id=scan_id,
            finding_id=finding_id,
            status=plan.status,
            diff=plan.diff if plan.status == PatchStatus.PLANNED else None,
            target_file=plan.target_file,
            line_number=plan.line_number,
            logger_introduced=plan.logger_introduced,
            refusal_reason=plan.refusal_reason,
            manual_recommendation=plan.manual_recommendation,
            validation_passed=validation_passed,
        )
