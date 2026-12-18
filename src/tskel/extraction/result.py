"""Detached extraction values shared by analysis and output consumers."""

from dataclasses import dataclass, field

from .find_rules import CommentTagMatch, FindRuleResult
from ..relation.relation_models import RelationFact
from ..models import FileStructure


@dataclass
class ExtractionResult:
    """Carry detached output data from one parsed source file."""

    file_name: str
    structure_lines: list[str]
    comment_tags: list[str]
    is_entry: bool
    class_names: list[str]
    size_bytes: int
    find_results: list[FindRuleResult] = field(default_factory=list)
    relation_facts: list[RelationFact] = field(default_factory=list)
    inheritance_facts: list[RelationFact] = field(default_factory=list)
    structure_spans: list[tuple[int, int, int, int]] = field(default_factory=list)
    structure: FileStructure = field(default_factory=FileStructure)
    structure_line_kinds: dict[int, str] = field(default_factory=dict)
    comment_tag_matches: list[CommentTagMatch] = field(default_factory=list)
    content_matches: bool = True
