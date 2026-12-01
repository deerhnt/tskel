"""Common document assembly contract and shared source preparation utilities."""

from abc import ABC, abstractmethod
import os

from ..configuration import Segment
from ..extraction.result import ExtractionResult
from ..relation.relation_models import DisplayRelation, RelationConfigure
from ..relation.relation_resolver import RelationResolver
from ..output.generation_result import PartitionDocument


class OutputRenderer(ABC):
    """Assemble extracted file values into an untransformed document and partitions."""

    @property
    def requires_structure(self) -> bool:
        return False

    def validate_segment(self, segment: Segment) -> None:
        """Reject invalid segmentation before the caller reads source files."""
        if not isinstance(segment, Segment):
            raise ValueError("segment must be a Segment enum member.")

    def render_with_metadata(
        self, extracted: list[tuple[ExtractionResult, str]], segment: Segment, partition_prefix: str,
    ) -> tuple[str, list[PartitionDocument], dict[int, str]]:
        """Render plain content with optional semantic presentation metadata."""
        document, partitions = self.render(extracted, segment, partition_prefix)
        return document, partitions, {}

    @abstractmethod
    def render(
        self, extracted: list[tuple[ExtractionResult, str]], segment: Segment, partition_prefix: str,
    ) -> tuple[str, list[PartitionDocument]]:
        """Render files with validated segmentation, without reporting or output I/O."""
        ...


def _partition_relative_path(relative_path: str, segment: Segment, extension: str) -> str:
    """Map a source to a file or directory partition while protecting the root name."""
    if segment is Segment.FILE:
        return relative_path + extension
    root_name = "_root" + extension
    parent_path = os.path.dirname(relative_path)
    if parent_path in ("", "."):
        return root_name
    partition_path = os.sep.join(parent_path.split(os.sep)[:segment]) + extension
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
