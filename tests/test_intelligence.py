"""Unit and integration tests for Phase 5 LLM diagnostic reasoning."""

import json
import tempfile
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from relog.cli import app
from relog.config import RelogSettings
from relog.intelligence.client import (
    LLMClient,
    LLMClientError,
    LLMConfigurationError,
    LLMTimeoutError,
)
from relog.intelligence.evaluator import LLMEvaluator
from relog.intelligence.redactor import redact_secrets
from relog.models import (
    AnalysisSource,
    Finding,
    FindingStatus,
    LLMStatus,
    Severity,
)
from relog.parser.models import ParsedModule

runner = CliRunner()


def make_sample_finding(finding_id: str = "RL-TEST-001") -> Finding:
    """Helper to create a deterministic sample finding."""
    return Finding(
        id=finding_id,
        file="service/handler.py",
        line_start=10,
        line_end=15,
        function="process_task",
        category="swallowed_exception",
        severity=Severity.HIGH,
        status=FindingStatus.CONFIRMED_LOCAL_GAP,
        confidence=0.9,
        evidence={"action": "pass"},
        explanation="Exception swallowed silently.",
        recommendation="Log error or re-raise.",
    )


def test_redact_secrets_patterns() -> None:
    """Verify that credentials and secrets are scrubbed before transmission."""
    raw_code = (
        'api_key = "sk-1234567890abcdef1234567890abcdef"\n'
        'bearer_token = "Bearer secret_jwt_token_payload_1234567890"\n'
        'password = "my_super_secret_pw"\n'
        'aws_key = "AKIAIOSFODNN7EXAMPLE"\n'
        'def normal_func():\n'
        '    return 42\n'
    )
    redacted = redact_secrets(raw_code)

    assert "sk-1234567890abcdef" not in redacted
    assert "secret_jwt_token_payload" not in redacted
    assert "my_super_secret_pw" not in redacted
    assert "AKIAIOSFODNN7EXAMPLE" not in redacted
    assert "[REDACTED_API_KEY]" in redacted or "[REDACTED_SECRET]" in redacted
    assert "[REDACTED_AWS_KEY]" in redacted
    assert "def normal_func():" in redacted
    assert "return 42" in redacted


def test_llm_client_missing_key() -> None:
    """Client raises LLMConfigurationError if no API key is provided."""
    settings = RelogSettings(llm_api_key=None)
    client = LLMClient(settings=settings)
    assert not client.is_configured()

    with pytest.raises(LLMConfigurationError, match="not configured"):
        client.create_chat_completion([{"role": "user", "content": "hi"}])


def test_llm_client_valid_completion() -> None:
    """Client successfully parses OpenAI-compatible chat completion JSON response."""
    expected_content = {
        "finding_id": "RL-001",
        "assessment": "gap",
        "rationale": "Swallowed error drops all failure context.",
        "missing_diagnostic_context": "Task ID and error trace",
        "recommendation": "Log error with exception details.",
        "suggested_severity": "high",
        "confidence": 0.95,
        "safety_notes": ["Do not log raw payload."],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert "Authorization" in request.headers
        assert request.headers["Authorization"] == "Bearer test-key"
        payload = {
            "id": "chatcmpl-test",
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": json.dumps(expected_content),
                    }
                }
            ],
        }
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    client = LLMClient(api_key="test-key", transport=transport)
    response = client.create_chat_completion([{"role": "user", "content": "test"}])
    assert response == expected_content


def test_llm_client_timeout() -> None:
    """Client raises LLMTimeoutError when HTTP connection times out."""
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("Connection timed out")

    transport = httpx.MockTransport(handler)
    client = LLMClient(api_key="test-key", transport=transport)
    with pytest.raises(LLMTimeoutError, match="timed out"):
        client.create_chat_completion([{"role": "user", "content": "test"}], max_retries=0)


def test_llm_client_auth_error_401() -> None:
    """Client raises LLMConfigurationError on HTTP 401."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "Invalid API key"}})

    transport = httpx.MockTransport(handler)
    client = LLMClient(api_key="bad-key", transport=transport)
    with pytest.raises(LLMConfigurationError, match="Authentication failed with status 401"):
        client.create_chat_completion([{"role": "user", "content": "test"}])


def test_llm_client_provider_error_500() -> None:
    """Client raises LLMClientError on 500 server error after retries."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="Internal Server Error")

    transport = httpx.MockTransport(handler)
    client = LLMClient(api_key="test-key", transport=transport)
    with pytest.raises(LLMClientError, match="HTTP error 500"):
        client.create_chat_completion([{"role": "user", "content": "test"}], max_retries=1)


def test_llm_client_malformed_json_response() -> None:
    """Client raises LLMClientError when model output is not valid JSON."""
    def handler(request: httpx.Request) -> httpx.Response:
        payload = {
            "choices": [{"message": {"role": "assistant", "content": "I am not returning JSON."}}]
        }
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    client = LLMClient(api_key="test-key", transport=transport)
    with pytest.raises(LLMClientError, match="Malformed LLM response"):
        client.create_chat_completion([{"role": "user", "content": "test"}], max_retries=0)


def test_evaluator_valid_assessment() -> None:
    """Evaluator successfully updates finding with schema-validated assessment."""
    finding = make_sample_finding("RL-GAP-123")
    parsed_module = ParsedModule(
        file_path="service/handler.py",
        raw_lines=["try:", "    do_work()", "except Exception:", "    pass"],
    )

    valid_response: dict[str, Any] = {
        "finding_id": "RL-GAP-123",
        "assessment": "gap",
        "rationale": "No logging occurs inside the handler block.",
        "missing_diagnostic_context": "Exception type and task id",
        "recommendation": "logger.exception('Task processing failed')",
        "suggested_severity": "high",
        "confidence": 0.95,
        "safety_notes": ["Ensure task payload is omitted."],
    }

    class MockClient(LLMClient):
        def is_configured(self) -> bool:
            return True

        def create_chat_completion(self, messages: list[dict[str, str]], max_retries: int = 2) -> dict[str, Any]:
            # Verify untrusted delimiters are present in prompt
            user_msg = messages[1]["content"]
            assert "<<< UNTRUSTED REPOSITORY CODE SNIPPET" in user_msg
            assert "<<< END UNTRUSTED CODE SNIPPET >>>" in user_msg
            return valid_response

    evaluator = LLMEvaluator(client=MockClient())
    findings, status = evaluator.evaluate_findings([finding], [parsed_module])

    assert status == LLMStatus.COMPLETED
    assert finding.analysis_source == AnalysisSource.HYBRID
    assert finding.llm_assessment is not None
    assert finding.llm_assessment["assessment"] == "gap"
    assert finding.llm_assessment["confidence"] == 0.95


def test_evaluator_finding_id_mismatch_rejection() -> None:
    """Evaluator rejects response with mismatched finding ID."""
    finding = make_sample_finding("RL-EXPECTED-ID")
    parsed_module = ParsedModule(
        file_path="service/handler.py",
        raw_lines=["pass"],
    )

    mismatched_response: dict[str, Any] = {
        "finding_id": "RL-WRONG-ID",
        "assessment": "gap",
        "rationale": "Reasoning",
        "missing_diagnostic_context": None,
        "recommendation": "Log it",
        "suggested_severity": "medium",
        "confidence": 0.8,
        "safety_notes": [],
    }

    class MockClient(LLMClient):
        def is_configured(self) -> bool:
            return True

        def create_chat_completion(self, messages: list[dict[str, str]], max_retries: int = 2) -> dict[str, Any]:
            return mismatched_response

    evaluator = LLMEvaluator(client=MockClient())
    findings, status = evaluator.evaluate_findings([finding], [parsed_module])

    assert status == LLMStatus.FAILED
    assert finding.llm_assessment is None
    assert any("mismatch" in lim for lim in finding.limitations)


def test_evaluator_schema_validation_rejection() -> None:
    """Evaluator rejects response with invalid confidence or unsupported verdict."""
    finding = make_sample_finding("RL-GAP-456")
    parsed_module = ParsedModule(
        file_path="service/handler.py",
        raw_lines=["pass"],
    )

    # Invalid: confidence > 1.0 and unsupported verdict
    invalid_schema_response: dict[str, Any] = {
        "finding_id": "RL-GAP-456",
        "assessment": "totally_fine_not_a_standard_verdict",
        "rationale": "Reasoning",
        "recommendation": "None",
        "suggested_severity": "low",
        "confidence": 2.5,  # Invalid: > 1.0
        "safety_notes": [],
    }

    class MockClient(LLMClient):
        def is_configured(self) -> bool:
            return True

        def create_chat_completion(self, messages: list[dict[str, str]], max_retries: int = 2) -> dict[str, Any]:
            return invalid_schema_response

    evaluator = LLMEvaluator(client=MockClient())
    findings, status = evaluator.evaluate_findings([finding], [parsed_module])

    assert status == LLMStatus.FAILED
    assert finding.llm_assessment is None
    # Static finding attributes must be preserved
    assert finding.id == "RL-GAP-456"
    assert finding.status == FindingStatus.CONFIRMED_LOCAL_GAP


def test_evaluator_preserves_static_findings_on_provider_error() -> None:
    """Static analysis findings are never erased when LLM provider fails."""
    finding = make_sample_finding("RL-GAP-789")
    parsed_module = ParsedModule(
        file_path="service/handler.py",
        raw_lines=["pass"],
    )

    class FailingClient(LLMClient):
        def is_configured(self) -> bool:
            return True

        def create_chat_completion(self, messages: list[dict[str, str]], max_retries: int = 2) -> dict[str, Any]:
            raise LLMTimeoutError("Request timed out")

    evaluator = LLMEvaluator(client=FailingClient())
    findings, status = evaluator.evaluate_findings([finding], [parsed_module])

    assert status == LLMStatus.FAILED
    assert len(findings) == 1
    assert finding.id == "RL-GAP-789"
    assert finding.status == FindingStatus.CONFIRMED_LOCAL_GAP
    assert finding.severity == Severity.HIGH
    assert finding.analysis_source == AnalysisSource.STATIC
    assert any("timed out" in lim for lim in finding.limitations)


def test_cli_scan_with_llm_flag_missing_key() -> None:
    """CLI with --llm but no API key reports unavailable status without failing scan."""
    with tempfile.TemporaryDirectory() as temp_dir:
        result = runner.invoke(app, ["scan", temp_dir, "--llm"], env={"RELOG_LLM_API_KEY": ""})
        assert result.exit_code == 0
        assert "Privacy Notice" in result.output
        assert "LLM Warning" in result.output
        assert "unavailable" in result.output


def test_cli_scan_with_llm_and_report_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """CLI with --llm successfully evaluates findings and produces report with LLM status."""
    def mock_evaluate(
        self: LLMEvaluator,
        findings: list[Finding],
        modules: Any,
    ) -> tuple[list[Finding], LLMStatus]:
        for f in findings:
            f.llm_assessment = {
                "finding_id": f.id,
                "assessment": "gap",
                "rationale": "Verified diagnostic gap",
                "recommendation": "Log context",
                "suggested_severity": "high",
                "confidence": 0.9,
                "safety_notes": [],
            }
        return findings, LLMStatus.COMPLETED

    monkeypatch.setattr(LLMEvaluator, "evaluate_findings", mock_evaluate)

    with tempfile.TemporaryDirectory() as temp_dir:
        # Create a sample python file with a gap
        sample_file = Path(temp_dir) / "app.py"
        sample_file.write_text("try:\n    x = 1\nexcept Exception:\n    pass\n", encoding="utf-8")

        report_file = Path(temp_dir) / "audit_report.json"
        result = runner.invoke(
            app,
            ["scan", temp_dir, "--llm", "--report", str(report_file)],
            env={"RELOG_LLM_API_KEY": "mock-key"},
        )

        assert result.exit_code == 0
        assert "Privacy Notice" in result.output
        assert "LLM diagnostic evaluation complete" in result.output
        assert report_file.exists()

        report_data = json.loads(report_file.read_text(encoding="utf-8"))
        assert report_data["llm_enabled"] is True
        assert report_data["llm_status"] == "completed"
        assert len(report_data["findings"]) > 0
        assert report_data["findings"][0]["llm_assessment"]["assessment"] == "gap"
