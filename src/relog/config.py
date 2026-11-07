"""Configuration settings for Relog."""

from pydantic import Field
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


def get_settings() -> RelogSettings:
    """Return a fresh instance of the application settings."""
    return RelogSettings()

