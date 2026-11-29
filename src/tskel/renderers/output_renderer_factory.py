"""Construct a renderer for validated output settings."""

from ..configuration import DEFAULT_JSON_LEVEL, OUTPUT_EXTENSIONS
from ..language_handlers import STYLE_NAMES
from ..output.diagram_graph import DiagramGraphBuilder
from ..output.diagram_notation import DiagramNotation, MermaidNotation, PlantUmlNotation
from ..output.outline_formatter import OutlineFormatter
from ..relation.relation_models import RelationConfigure
from ..relation.relation_resolver import RelationResolver
from .diagram_output_renderer import DiagramOutputRenderer
from .json_output_renderer import JsonOutputRenderer
from .output_renderer import OutputRenderer
from .text_output_renderer import TextOutputRenderer


class OutputRendererFactory:
    """Select the renderer for one output format and signature style."""

    def __init__(self, output_format: str, style: str) -> None:
        if output_format not in OUTPUT_EXTENSIONS:
            raise ValueError("format must be one of: " + ", ".join(OUTPUT_EXTENSIONS) + ".")
        if style not in STYLE_NAMES:
            raise ValueError("Unknown language style: " + style)
        self._output_format = output_format
        self._style = style

    def create(
        self, relation: RelationConfigure, *,
        outline_formatter: OutlineFormatter | None = None,
        resolver: RelationResolver | None = None,
        builder: DiagramGraphBuilder | None = None,
        notation: DiagramNotation | None = None,
        json_compact: bool = False,
        json_level: int = DEFAULT_JSON_LEVEL,
        title: str | None = None,
    ) -> OutputRenderer:
        """Build the selected renderer using any supplied collaborators."""
        if self._output_format == "text":
            return TextOutputRenderer(
                outline_formatter if outline_formatter is not None else OutlineFormatter(),
                resolver if resolver is not None else RelationResolver(), relation, title=title,
            )
        if self._output_format == "json":
            return JsonOutputRenderer(
                resolver if resolver is not None else RelationResolver(), relation,
                compact=json_compact, level=json_level, title=title,
            )
        if notation is None:
            notation = PlantUmlNotation(self._style) if self._output_format == "plantuml" else MermaidNotation(self._style)
        graph_builder = builder if builder is not None else DiagramGraphBuilder(resolver)
        return DiagramOutputRenderer(graph_builder, notation, relation, OUTPUT_EXTENSIONS[self._output_format])
