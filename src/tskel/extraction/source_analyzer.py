"""Coordinate extraction stages for an already parsed source."""

import os

from .ast_walker import AstWalker
from .comment_extractor import CommentType, resolve_comment_types
from ..integration.extensions import ExtractionTransform
from .find_rules import CommentTagExtractor, FindRuleExtractor
from ..language_handlers import LanguageHandler
from ..relation.relation_extractor import RelationExtractor
from ..relation.relation_models import RelationConfigure, RelationFact
# Preserve the native-context exports of the supported analysis module.
from ..language_parser.parsed_source import ParsedSource, parse_source
from ..language_parser.source_nodes import SourceLineReader, SourceNodeSearch
from .result import ExtractionResult
from .content_filter import ContentFilter, ContentQuery
from .structure_extractor import StructureExtractor
from ..models import FileStructure


class SourceAnalyzer:
    """Extract configured output from an existing tree without file I/O or parsing."""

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
        self._extraction_transform = extraction_transform
        self._content_filter = ContentFilter(handler, content_filters)
        self._relation_enabled = relation is not None and relation.enable
        self._extract_match_relations = extract_match_relations
        self._walker = (
            walker
            if walker is not None
            else AstWalker(
                handler,
                include_comments=include_comments,
                comment_types=comment_types,
                retain_constructors=self._relation_enabled,
                style=style,
                public_only=public_only,
            )
        )
        self._annotator = annotator if annotator is not None else CommentTagExtractor()
        self._find_rule_extractor = find_rule_extractor if find_rule_extractor is not None else FindRuleExtractor()
        self._node_search = (
            node_search if node_search is not None else SourceNodeSearch(handler, (self._annotator, self._find_rule_extractor))
        )
        self._relation_extractor = self._select_relation_extractor(
            relation_extractor, relation, extract_match_relations,
        )
        self._structure_extractor = self._select_structure_extractor(
            structure_extractor, extract_structure, resolve_comment_types(include_comments, comment_types), public_only,
        )

    def _select_relation_extractor(
        self, supplied: RelationExtractor | None, settings: RelationConfigure | None, extract_match_relations: bool,
    ) -> RelationExtractor | None:
        """Keep relation analysis disabled unless enabled by relation settings or match-relation."""
        if (settings is None or not settings.enable) and not extract_match_relations:
            return None
        return supplied if supplied is not None else RelationExtractor(self._handler)

    def _select_structure_extractor(
        self, supplied: StructureExtractor | None, enabled: bool, comment_types: set[CommentType], public_only: bool,
    ) -> StructureExtractor | None:
        """Select a structured extractor only for the structured output path."""
        if not enabled:
            return None
        return supplied if supplied is not None else StructureExtractor(self._handler, comment_types, public_only)

    def analyze(self, parsed: ParsedSource, source_name: str = "<memory>") -> ExtractionResult:
        """Extract detached values, resetting searches and retaining source error context.

        The context must use this analyzer's handler and the original bytes for
        its tree. Adopting a caller-owned tree does not validate byte identity.
        """
        if parsed.handler is not self._handler:
            raise ValueError("Parsed source must use the analyzer's handler instance.")
        source = parsed.source
        tree = parsed.tree
        reader = SourceLineReader(source)
        relation_facts: list[RelationFact] = []
        inheritance_facts: list[RelationFact] = []
        try:
            if self._relation_extractor is not None:
                if self._relation_enabled or not tree.root_node.has_error:
                    relation_facts = self._relation_extractor.extract(tree.root_node, source)
                if self._extract_match_relations:
                    inheritance_facts = self._relation_extractor.extract_inheritance(tree.root_node, source)
            self._node_search.search(tree.root_node, reader, tree.root_node.has_error)
            find_results = self._find_rule_extractor.get_results()
            comment_tags = self._annotator.get_results()
        except ValueError as error:
            raise ValueError(f"'{source_name}': {error}") from error
        if self._structure_extractor is not None:
            structure = self._structure_extractor.extract(tree.root_node, source)
            class_names = list(structure.class_names)
            structure_lines: list[str] = []
            structure_spans: list[tuple[int, int, int, int]] = []
            line_kinds: dict[int, str] = {}
        else:
            structure = FileStructure()
            walk_result = self._walker.walk_with_metadata(tree.root_node, source)
            structure_lines = walk_result.lines
            structure_spans = walk_result.spans
            line_kinds = walk_result.line_kinds
            class_names = walk_result.class_names
        content_matches = self._content_filter.matches(tree.root_node, source)
        result = ExtractionResult(
            file_name=os.path.basename(source_name),
            structure_lines=structure_lines,
            comment_tags=comment_tags,
            is_entry=self._handler.detect_entry_point(source),
            class_names=class_names,
            size_bytes=len(source),
            content_matches=content_matches,
            find_results=find_results,
            relation_facts=relation_facts,
            inheritance_facts=inheritance_facts,
            structure_spans=structure_spans,
            structure=structure,
            structure_line_kinds=line_kinds,
            comment_tag_matches=self._annotator.get_matches(),
        )
        if self._extraction_transform is not None:
            result = self._extraction_transform.transform(parsed, result)
        result.content_matches = content_matches
        return result
