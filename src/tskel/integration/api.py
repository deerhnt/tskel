"""Shared generator construction and argument-based in-process generation."""

import os
from functools import partial

from ..arguments import parse_configuration
from .extensions import OutputTransform, ExtractionTransform
from ..extraction.comment_extractor import CommentType
from ..extraction.content_filter import ContentQuery
from ..configuration import GeneratorConfig, Segment
from ..process.file_processor import FileProcessor
from ..extraction.find_rules import CommentTagExtractor, FindRule, FindRuleExtractor
from ..language_handlers import LanguageHandler, create_default_handlers
from ..output.report import ReportBuilder
from ..process.context_generator import ContextGenerator
from ..output.generation_result import GenerationResult
from ..relation.relation_models import RelationConfigure
from ..renderers.output_renderer_factory import OutputRendererFactory


def create_generator(
    config: GeneratorConfig | None = None,
    *,
    report_builder: ReportBuilder | None = None,
    extraction_transform: ExtractionTransform | None = None,
    output_transform: OutputTransform | None = None,
) -> ContextGenerator:
    """Assemble a generator; leave YAML loading, generation, and saving to callers.

    Defaults follow GeneratorConfig, including enabled documentation comments.
    Paths, segmentation, and output destinations are not executed here.
    """
    settings = config if config is not None else GeneratorConfig()
    comment_types = set(settings.comment_scope) if settings.enable_comment else set()
    relation = settings.relation if settings.relation is not None else RelationConfigure()
    renderer = OutputRendererFactory(settings.format, settings.style).create(
        relation,
        json_compact=settings.json_compact, json_level=settings.json_level, title=settings.title,
    )
    return ContextGenerator(
        create_default_handlers(),
        exclude_regex=list(settings.excludes),
        globs=list(settings.globs),
        comment_types=comment_types,
        disable_gitignore=settings.disable_gitignore,
        disable_excludes_default=settings.disable_excludes_default,
        report_builder=report_builder,
        file_processor_factory=partial(
            _build_file_processor,
            comment_tag_lines=settings.comment_tag_lines,
            comment_tag_disable_lines=settings.comment_tag_disable_lines,
            find_rules=tuple(settings.find_rules),
            public_only=settings.public_only,
            relation=relation,
            extract_structure=renderer.requires_structure,
            style=settings.style,
            extraction_transform=extraction_transform,
            content_filters=settings.content_filters,
            extract_match_relations=bool(settings.match_relation and settings.content_filters),
        ),
        selected_lang=settings.lang,
        relation=relation,
        output_format=settings.format,
        output_renderer=renderer,
        style=settings.style,
        output_transform=output_transform,
        match_relation=settings.match_relation if settings.content_filters else frozenset(),
    )


def _build_file_processor(
    handler: LanguageHandler,
    comment_types: set[CommentType],
    *,
    comment_tag_lines: bool,
    comment_tag_disable_lines: bool,
    find_rules: tuple[FindRule, ...],
    public_only: bool,
    relation: RelationConfigure,
    extract_structure: bool,
    style: str,
    extraction_transform: ExtractionTransform | None,
    content_filters: tuple[ContentQuery, ...],
    extract_match_relations: bool,
) -> FileProcessor:
    return FileProcessor(
        handler,
        comment_types=comment_types,
        annotator=CommentTagExtractor(enabled=comment_tag_lines, disable_lines=comment_tag_disable_lines),
        find_rule_extractor=FindRuleExtractor(find_rules),
        relation=relation,
        extract_structure=extract_structure,
        public_only=public_only,
        style=style,
        extraction_transform=extraction_transform,
        content_filters=content_filters,
        extract_match_relations=extract_match_relations,
    )


def generate_from_args(
    args: list[str],
    *,
    extraction_transform: ExtractionTransform | None = None,
    output_transform: OutputTransform | None = None,
) -> GenerationResult:
    """Generate using CLI/YAML settings without printing, saving, or exiting."""
    return _generate_configured(
        parse_configuration(args),
        extraction_transform=extraction_transform,
        output_transform=output_transform,
    )


def _generate_configured(
    config: GeneratorConfig,
    *,
    extraction_transform: ExtractionTransform | None = None,
    output_transform: OutputTransform | None = None,
) -> GenerationResult:
    """Apply the common CLI generation settings without performing output I/O."""
    generator = create_generator(
        config,
        extraction_transform=extraction_transform,
        output_transform=output_transform,
    )
    segment = config.segment if config.file is not None else Segment.NONE
    return generator.generate_with_report(
        config.paths, segment=segment, partition_prefix=_resolve_partition_prefix(config, segment),
    )


def _resolve_partition_prefix(config: GeneratorConfig, segment: Segment) -> str:
    if segment is Segment.NONE or config.file is None:
        return ""
    index_path = os.path.abspath(config.file)
    output_root = os.path.abspath(config.segment_dir)
    try:
        partition_prefix = os.path.relpath(output_root, start=os.path.dirname(index_path))
    except ValueError:
        partition_prefix = output_root.replace(os.sep, "/")
    return "" if partition_prefix == "." else partition_prefix


