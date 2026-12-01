"""Assemble graph-based documents independently of diagram notation."""

import os

from ..configuration import Segment
from ..extraction.result import ExtractionResult
from ..relation.relation_models import RelationConfigure
from ..output.diagram_notation import DiagramNotation
from ..output.diagram_graph import DiagramGraphBuilder
from .output_renderer import OutputRenderer, _partition_relative_path
from ..output.generation_result import PartitionDocument


class DiagramOutputRenderer(OutputRenderer):
    """Assemble whole and partitioned graphs with an interchangeable notation renderer."""

    def __init__(
        self, builder: DiagramGraphBuilder, notation: DiagramNotation, settings: RelationConfigure, extension: str,
    ) -> None:
        """Retain graph assembly, notation, and partition-suffix choices."""
        self._builder = builder
        self._notation = notation
        self._settings = settings
        self._extension = extension

    @property
    def requires_structure(self) -> bool:
        return True

    def render(
        self, extracted: list[tuple[ExtractionResult, str]], segment: Segment, partition_prefix: str,
    ) -> tuple[str, list[PartitionDocument]]:
        """Render one graph or a linked overview with standalone graph partitions."""
        graph = self._builder.build(extracted, self._settings)
        grouped: dict[str, set[str]] = {}
        if segment is not Segment.NONE:
            for _result, path in extracted:
                grouped.setdefault(_partition_relative_path(path, segment, self._extension), set()).add(path)
        partitions: list[PartitionDocument] = []
        for path, sources in sorted(grouped.items()):
            selected = self._builder.partition(graph, sources)
            partitions.append(PartitionDocument(
                path, self._notation.render(selected), [node.declaration.qualified_name for node in selected.nodes],
            ))
        prefix = partition_prefix.replace(os.sep, "/").rstrip("/")
        links = tuple((prefix + "/" if prefix else "") + item.relative_path.replace(os.sep, "/")
                      for item in partitions)
        return self._notation.render(graph, links, overview=segment is not Segment.NONE), partitions
