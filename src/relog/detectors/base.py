"""Base protocol and definitions for Relog deterministic detectors."""

from typing import Protocol

from relog.models import Finding
from relog.parser.models import ParsedModule


class Detector(Protocol):
    """Protocol that all deterministic detectors must implement."""

    name: str

    def detect(self, module: ParsedModule) -> list[Finding]:
        """Analyze a parsed Python module and return candidate findings."""
        ...

