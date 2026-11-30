"""OpenAI-compatible HTTP client abstraction for LLM completions."""

import json
from typing import Any, cast

import httpx

from relog.config import RelogSettings, get_settings


class LLMClientError(Exception):
    """Base exception for LLM provider errors."""


class LLMConfigurationError(LLMClientError):
    """Raised when the LLM provider configuration is missing or invalid."""


class LLMTimeoutError(LLMClientError):
    """Raised when the remote provider request times out."""


class LLMClient:
    """HTTP client for communicating with OpenAI-compatible chat completion endpoints."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        settings: RelogSettings | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if settings is None:
            settings = get_settings()

        self.api_key = api_key if api_key is not None else settings.llm_api_key
        self.base_url = (base_url or settings.llm_base_url).rstrip("/")
        self.model = model or settings.llm_model
        self.timeout = timeout_seconds or settings.llm_timeout_seconds
        self._transport = transport

    def is_configured(self) -> bool:
        """Check if an API key is provided and non-empty."""
        return bool(self.api_key and self.api_key.strip())

    def create_chat_completion(
        self,
        messages: list[dict[str, str]],
        max_retries: int = 2,
    ) -> dict[str, Any]:
        """Send a chat completion request and return the parsed JSON response object."""
        if not self.is_configured():
            raise LLMConfigurationError(
                "LLM API key is not configured. Set RELOG_LLM_API_KEY environment variable."
            )

        endpoint = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Relog-Auditor/0.1.0",
        }
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }

        last_error: Exception | None = None

        for _attempt in range(max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
                    response = client.post(endpoint, headers=headers, json=body)
                    response.raise_for_status()
                    data = response.json()
                    content = data["choices"][0]["message"]["content"]
                    parsed = json.loads(content)
                    if not isinstance(parsed, dict):
                        raise LLMClientError("Provider response content was not a JSON object")
                    return cast(dict[str, Any], parsed)

            except httpx.TimeoutException as err:
                last_error = LLMTimeoutError(f"LLM request timed out after {self.timeout}s")
                last_error.__cause__ = err
            except httpx.HTTPStatusError as err:
                status = err.response.status_code
                if status in {401, 403}:
                    raise LLMConfigurationError(f"Authentication failed with status {status}") from err
                last_error = LLMClientError(f"Provider returned HTTP error {status}: {err.response.text}")
                last_error.__cause__ = err
            except (json.JSONDecodeError, KeyError, IndexError) as err:
                last_error = LLMClientError(f"Malformed LLM response: {err}")
                last_error.__cause__ = err
            except Exception as err:
                last_error = LLMClientError(f"Unexpected provider error: {err}")
                last_error.__cause__ = err

        if last_error:
            raise last_error
        raise LLMClientError("LLM call failed with unknown error")
