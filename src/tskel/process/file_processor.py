"""Read and parse one source file for analysis."""

import os as os
from collections.abc import Callable

from ..integration.extensions import ExtractionTransform
from ..extraction.find_rules import CommentTagExtractor, FindRuleExtractor
from ..extraction.source_analyzer import SourceAnalyzer
from ..language_parser.parsed_source import parse_source
from ..extraction.result import ExtractionResult
from ..extraction.ast_walker import AstWalker
from ..extraction.comment_extractor import CommentType
from ..extraction.content_filter import ContentQuery
from ..language_handlers import LanguageHandler
from ..language_parser.source_nodes import SourceNodeSearch
from ..relation.relation_extractor import RelationExtractor
from ..relation.relation_models import RelationConfigure
from ..extraction.structure_extractor import StructureExtractor

# These names remain available through the supported file_processor imports.
from .file_collector import (
    EXCLUDES_DEFAULT as EXCLUDES_DEFAULT,
    FileCollector as FileCollector,
    GitIgnoreMatcher as GitIgnoreMatcher,
    SourcePathFilter as SourcePathFilter,
)


class FileProcessor:
    """Reads one source file and returns its structured extraction result."""

    def __init__(
        self,
        handler: LanguageHandler,
        include_comments: bool = False,
        walker: AstWalker | None = None,
        annotator: CommentTagExtractor | None = None,
        comment_types: set[CommentType] | None = None,
        find_rule_extractor: FindRuleExtractor | None = None,
        relation: RelationConfigure | None = None,
        extract_structure: bool = False,
        public_only: bool = False,
        style: str = "auto",
        node_search: SourceNodeSearch | None = None,
        relation_extractor: RelationExtractor | None = None,
        structure_extractor: StructureExtractor | None = None,
        extraction_transform: ExtractionTransform | None = None,
        content_filters: tuple[ContentQuery, ...] = (),
        extract_match_relations: bool = False,
    ) -> None:
        self._handler = handler
        self._analyzer = SourceAnalyzer(
            handler,
            include_comments=include_comments,
            walker=walker,
            annotator=annotator,
            comment_types=comment_types,
            find_rule_extractor=find_rule_extractor,
            relation=relation,
            extract_structure=extract_structure,
            public_only=public_only,
            style=style,
            node_search=node_search,
            relation_extractor=relation_extractor,
            structure_extractor=structure_extractor,
            extraction_transform=extraction_transform,
            content_filters=content_filters,
            extract_match_relations=extract_match_relations,
        )

    def process(self, path: str) -> ExtractionResult:
        """Read and parse a file once, then delegate extraction of detached values."""
        with open(path, "rb") as file_handle:
            parsed = parse_source(file_handle.read(), self._handler)
        return self._analyzer.analyze(parsed, source_name=path)
