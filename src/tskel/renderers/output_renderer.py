"""Common document assembly contract and shared source preparation utilities."""

from abc import ABC, abstractmethod
import os

from ..extraction.result import ExtractionResult
from ..relation.relation_models import DisplayRelation, RelationConfigure
from ..relation.relation_resolver import RelationResolver
from ..output.generation_result import PartitionDocument


class OutputRenderer(ABC):
    """Assemble extracted file values into an untransformed document and partitions."""

    @property
    def requires_structure(self) -> bool:
        return False

    def validate_segment(self, segment: int) -> None:
        """Reject invalid segmentation before the caller reads source files."""
        if type(segment) is not int or not 0 <= segment <= 5:
            raise ValueError("segment must be an integer from 0 to 5.")

    def render_with_metadata(
        self, extracted: list[tuple[ExtractionResult, str]], segment: int, partition_prefix: str,
    ) -> tuple[str, list[PartitionDocument], dict[int, str]]:
        """Render plain content with optional semantic presentation metadata."""
        document, partitions = self.render(extracted, segment, partition_prefix)
        return document, partitions, {}

    @abstractmethod
    def render(
        self, extracted: list[tuple[ExtractionResult, str]], segment: int, partition_prefix: str,
    ) -> tuple[str, list[PartitionDocument]]:
        """Render files with validated segmentation, without reporting or output I/O."""
        ...


def _partition_relative_path(relative_path: str, segment: int, extension: str) -> str:
    """Map one source path to a directory partition while protecting the root name."""
    root_name = "_root" + extension
    parent_path = os.path.dirname(relative_path)
    directory_parts = parent_path.split(os.sep) if parent_path not in ("", ".") else []
    if len(directory_parts) < segment:
        return root_name
    partition_parts = directory_parts[:segment]
    partition_parts[-1] += extension
    partition_path = os.path.join(*partition_parts)
    if os.path.normcase(partition_path) == os.path.normcase(root_name):
        raise ValueError(f"Segment output directory partition conflicts with reserved '{root_name}'.")
    return partition_path


def _resolve_outline_relations(
    extracted: list[tuple[ExtractionResult, str]], resolver: RelationResolver, settings: RelationConfigure,
) -> dict[str, list[DisplayRelation]]:
    """Prepare selected-input associations only when outline relations are enabled."""
    if not settings.enable:
        return {}
    return resolver.resolve([(path, result.relation_facts) for result, path in extracted])
