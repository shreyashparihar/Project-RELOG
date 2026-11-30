"""Data models for repository scanning and file inventory."""

from pydantic import BaseModel, Field


class ScannedFile(BaseModel):
    """Metadata for a successfully discovered and admitted Python source file."""

    path: str = Field(..., description="Repository-relative file path in POSIX format.")
    size_bytes: int = Field(..., ge=0, description="Size of the file in bytes.")


class SkippedFile(BaseModel):
    """Record of a file or path excluded or skipped during repository scanning."""

    path: str = Field(..., description="Repository-relative path in POSIX format.")
    reason: str = Field(..., description="Reason for skipping the file.")
    size_bytes: int | None = Field(default=None, description="Size of the file in bytes if known.")


class ScanInventory(BaseModel):
    """Complete inventory of discovered, admitted, and skipped files."""

    repository_root: str = Field(..., description="Resolved root path of the scanned repository.")
    scanned_files: list[ScannedFile] = Field(default_factory=list)
    skipped_files: list[SkippedFile] = Field(default_factory=list)
    total_discovered: int = Field(default=0)
    total_scanned: int = Field(default=0)
    total_skipped: int = Field(default=0)
    limit_reached: bool = Field(default=False)

