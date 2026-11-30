"""Configuration settings for Relog."""

import os
from typing import Any

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class RelogSettings(BaseSettings):
    """Runtime configuration for Relog analysis and reporting."""

    model_config = SettingsConfigDict(
        env_prefix="RELOG_",
        env_file=".env",
        extra="ignore",
    )

    # Scanner limits
    max_file_size_bytes: int = Field(
        default=1_048_576,  # 1 MB
        description="Maximum file size in bytes to include during scanning.",
    )
    max_files: int = Field(
        default=5_000,
        description="Maximum number of Python files to scan.",
    )

    # Output defaults
    default_report_format: str = Field(
        default="json",
        description="Default format for report export (json, text).",
    )

    # Safe execution limits
    timeout_seconds: int = Field(
        default=30,
        description="Default timeout in seconds for validation or external operations.",
    )

    # Optional LLM configuration (Phase 5)
    llm_api_key: str | None = Field(
        default=None,
        description="Optional API key for LLM assessment provider.",
    )
    llm_base_url: str = Field(
        default="https://api.openai.com/v1",
        description="Base URL for OpenAI-compatible LLM endpoint.",
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        description="Model name to use for remote diagnostic assessment.",
    )
    llm_timeout_seconds: float = Field(
        default=30.0,
        description="Timeout in seconds for LLM HTTP requests.",
    )
    llm_max_context_chars: int = Field(
        default=4_000,
        description="Character budget cap for code snippets sent to LLM.",
    )

    @model_validator(mode="before")
    @classmethod
    def check_traceguard_fallbacks(cls, data: Any) -> Any:
        """Allow fallback to TRACEGUARD_LLM_* environment variables for compatibility."""
        if isinstance(data, dict):
            if not data.get("llm_api_key"):
                data["llm_api_key"] = os.environ.get("TRACEGUARD_LLM_API_KEY") or data.get("llm_api_key")
            if not data.get("llm_base_url"):
                data["llm_base_url"] = (
                    os.environ.get("TRACEGUARD_LLM_BASE_URL")
                    or data.get("llm_base_url")
                    or "https://api.openai.com/v1"
                )
            if not data.get("llm_model"):
                data["llm_model"] = (
                    os.environ.get("TRACEGUARD_LLM_MODEL")
                    or data.get("llm_model")
                    or "gpt-4o-mini"
                )
        return data


def get_settings() -> RelogSettings:
    """Return a fresh instance of the application settings."""
    return RelogSettings()
