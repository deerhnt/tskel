"""Context generation orchestration."""

import os
import sys
from collections.abc import Callable
from difflib import SequenceMatcher
from typing import Literal

from ..extraction.ast_walker import AstWalker
from ..extraction.comment_extractor import CommentType, resolve_comment_types
from ..extraction.match_relation import MatchRelationExpander, MatchRelationMode
from ..integration.extensions import OutputTransform
from ..extraction.result import ExtractionResult
from .file_collector import FileCollector
from .file_processor import FileProcessor
from ..output.generation_result import GenerationResult, PartitionDocument as PartitionDocument
from ..output.outline_formatter import OutlineFormatter
from ..configuration import DEFAULT_JSON_LEVEL, Segment
from ..configuration.models import normalize_segment
from ..output.diagram_notation import DiagramNotation
from ..output.diagram_graph import DiagramGraphBuilder
from ..renderers.output_renderer import OutputRenderer
from ..renderers.output_renderer_factory import OutputRendererFactory
from ..language_handlers import LanguageHandler
from ..output.report import ReportBuilder
from ..relation.relation_models import RelationConfigure
from ..relation.relation_resolver import RelationResolver


class ContextGenerator:
    """Coordinates source discovery, extraction, formatting, and reporting."""

    def __init__(
        self,
        handlers: list[LanguageHandler],
        exclude_regex: list[str] | None = None,
        include_comments: bool = False,
        disable_gitignore: bool = False,
        report_builder: ReportBuilder | None = None,
        outline_formatter: OutlineFormatter | None = None,
        collector: FileCollector | None = None,
        file_processor_factory: Callable[[LanguageHandler, set[CommentType]], FileProcessor] | None = None,
        comment_types: set[CommentType] | None = None,
        disable_excludes_default: bool = False,
        selected_lang: str | None = None,
        relation: RelationConfigure | None = None,
        output_format: str = "text",
        style: str = "auto",
        relation_resolver: RelationResolver | None = None,
        diagram_graph_builder: DiagramGraphBuilder | None = None,
        diagram_notation: DiagramNotation | None = None,
        output_transform: OutputTransform | None = None,
        output_renderer: OutputRenderer | None = None,
        globs: list[str] | None = None,
        json_compact: bool = False,
        json_level: int = DEFAULT_JSON_LEVEL,
        title: str | None = None,
        match_relation: frozenset[MatchRelationMode] = frozenset(),
    ) -> None:
        renderer_factory = OutputRendererFactory(output_format, style)
        self._output_format = output_format
        self._style = style
        self._output_transform = output_transform
        self._match_relation = match_relation
        self._match_relation_expander = MatchRelationExpander(relation_resolver)
        self._handlers = self._build_handler_map(handlers)
        self._relation = relation if relation is not None else RelationConfigure()
        selected_handler = self._resolve_selected_handler(selected_lang)
        if selected_lang is not None:
            self._handlers = (
                {extension: selected_handler for extension in self._handlers}
                if selected_handler is not None else {}
            )
        discovery_handlers = (
            [selected_handler]
            if selected_handler is not None
            else ([] if selected_lang is not None else handlers)
        )
        self._output_renderer = (
            output_renderer if output_renderer is not None else renderer_factory.create(
                self._relation, outline_formatter=outline_formatter,
                resolver=relation_resolver, builder=diagram_graph_builder, notation=diagram_notation,
                json_compact=json_compact, json_level=json_level, title=title,
            )
        )
        self._collector = (
            collector
            if collector is not None
            else FileCollector(
                discovery_handlers,
                exclude_regex=exclude_regex,
                disable_gitignore=disable_gitignore,
                globs=globs,
                disable_excludes_default=disable_excludes_default,
            )
        )
        self._comment_types = resolve_comment_types(include_comments, comment_types)
        self._report_builder = report_builder if report_builder is not None else ReportBuilder()
        self._file_processor_factory = file_processor_factory

    def _build_handler_map(self, handlers: list[LanguageHandler]) -> dict[str, LanguageHandler]:
        handler_map: dict[str, LanguageHandler] = {}
        for handler in handlers:
            for file_extension in handler.file_extensions:
                normalized = file_extension.lower()
                if normalized in handler_map:
                    raise ValueError(f"Duplicate file extension registered: '{file_extension}'.")
                handler_map[normalized] = handler
        return handler_map

    def _resolve_selected_handler(self, selected_lang: str | None) -> LanguageHandler | None:
        if selected_lang is None:
            return None
        normalized = "." + selected_lang.strip().lstrip(".").lower()
        return self._handlers.get(normalized)

    def generate(self, paths: list[str]) -> str:
        """Generate one context document for the selected files or directories."""
        self._output_renderer.validate_segment(Segment.NONE)
        document, _partitions = self._output_renderer.render(self._prepare_sources(paths), Segment.NONE, "")
        return self._transform_output(document)

    def generate_with_report(
        self, paths: list[str], segment: Segment | int | Literal["file"] = Segment.NONE, partition_prefix: str = "",
    ) -> GenerationResult:
        """Generate the document or segment index, partitions, and aggregate metadata."""
        mode = normalize_segment(segment)
        self._output_renderer.validate_segment(mode)
        extracted = self._prepare_sources(paths)
        document, partitions, line_kinds = self._output_renderer.render_with_metadata(extracted, mode, partition_prefix)
        transformed = self._transform_output(document)
        for partition in partitions:
            partition.document = self._transform_output(partition.document)
        report, count, class_names, total_size = self._report_builder.build(result for result, _path in extracted)
        return GenerationResult(
            document=transformed,
            report=report,
            processed_file_count=count,
            class_names=class_names,
            total_size_bytes=total_size,
            partitions=partitions,
            line_kinds=self._transform_line_kinds(document, transformed, line_kinds),
        )

    def _transform_line_kinds(self, original: str, transformed: str, line_kinds: dict[int, str]) -> dict[int, str]:
        """Retain semantic positions only for lines preserved by an output transform."""
        if original == transformed or not line_kinds:
            return line_kinds
        matcher = SequenceMatcher(None, original.splitlines(), transformed.splitlines(), autojunk=False)
        return {
            new_start + offset: line_kinds[old_start + offset]
            for old_start, new_start, size in matcher.get_matching_blocks()
            for offset in range(size)
            if old_start + offset in line_kinds
        }

    def _prepare_sources(self, paths: list[str]) -> list[tuple[ExtractionResult, str]]:
        """Discover selected sources and extract each file once using a common root."""
        files = self._collector.collect(paths)
        extracted = self._extract_files(files, self._source_base_path(paths))
        if self._match_relation and any(not result.content_matches for result, _path in extracted):
            return self._match_relation_expander.expand(extracted, self._match_relation)
        return [(result, path) for result, path in extracted if result.content_matches]

    def _transform_output(self, output: str) -> str:
        """Apply the caller's optional policy once to one rendered output."""
        if self._output_transform is not None:
            return self._output_transform.transform(output, self._output_format)
        return output

    def _source_base_path(self, paths: list[str]) -> str:
        """Derive the shared output base from selected files or directories."""
        bases = [os.path.abspath(path if os.path.isdir(path) else os.path.dirname(path) or ".") for path in paths]
        try:
            base = os.path.commonpath(bases)
        except ValueError as error:
            raise ValueError("Input paths must share a common filesystem root.") from error
        return base

    def _extract_files(self, files: list[str], base: str) -> list[tuple[ExtractionResult, str]]:
        """Read selected sources once using shared processors and retain value-only extraction results."""
        if not self._handlers:
            return []
        processors: dict[int, FileProcessor] = {}
        warned: set[str] = set()
        extracted: list[tuple[ExtractionResult, str]] = []
        for path in files:
            extension = os.path.splitext(path)[1].lower()
            handler = self._handlers.get(extension)
            if handler is None:
                continue
            if handler.missing_grammar is not None:
                if handler.missing_grammar not in warned:
                    warned.add(handler.missing_grammar)
                    print(
                        f"Warning: skipping {extension} files. Install the grammar with: "
                        f"pip install {handler.missing_grammar}",
                        file=sys.stderr,
                    )
                continue
            processor = processors.get(id(handler))
            if processor is None:
                if self._file_processor_factory is None:
                    processor = FileProcessor(
                        handler, comment_types=self._comment_types, relation=self._relation,
                        extract_structure=self._output_renderer.requires_structure, style=self._style,
                        extract_match_relations=bool(self._match_relation),
                    )
                else:
                    processor = self._file_processor_factory(handler, self._comment_types)
                processors[id(handler)] = processor
            result = processor.process(path)
            relative_path = os.path.relpath(path, start=base)
            extracted.append((result, relative_path))
        return extracted

__all__ = ["AstWalker", "ContextGenerator", "FileProcessor"]
