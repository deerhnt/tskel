"""Small contracts for customizing extraction values and rendered output."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..language_parser.parsed_source import ParsedSource
    from ..extraction.result import ExtractionResult


class ExtractionTransform(ABC):
    """Customize detached values using the original native parse context."""

    @abstractmethod
    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        """Return consistent extraction values without changing the parsed tree."""


class OutputTransform(ABC):
    """Customize rendered output text while preserving its selected syntax."""

    @abstractmethod
    def transform(self, output: str, output_format: str) -> str:
        """Return output text without changing reports, paths, or metadata."""
