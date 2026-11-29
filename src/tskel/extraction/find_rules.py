"""Per-node find rules and built-in comment-tag searches."""

from dataclasses import dataclass
from enum import Enum
import re

from tree_sitter import Node

from ..language_parser.source_nodes import AbstractNodeSearcher, SourceLine, SourceLineReader, SourceNodeKind


class FindTarget(str, Enum):
    COMMENT = "comment"
    NON_COMMENT = "non_comment"
    ALL = "all"


@dataclass(frozen=True)
class FindRule:
    id: str
    title: str
    pattern: re.Pattern[str]
    target: FindTarget = FindTarget.ALL
    disable_lines: bool = False
    whole_line: bool = False
    enabled: bool = True


@dataclass(frozen=True)
class FindRuleMatch:
    line_number: int
    text: str


@dataclass(frozen=True)
class FindRuleResult:
    id: str
    title: str
    matches: tuple[FindRuleMatch, ...]
    disable_lines: bool = False


class FindRuleExtractor(AbstractNodeSearcher):
    """Applies every eligible rule to each selected syntax node before advancing."""

    def __init__(self, rules: tuple[FindRule, ...] = ()) -> None:
        self._rules = tuple(rule for rule in rules if rule.enabled)
        self._comment_rules = tuple(
            (index, rule) for index, rule in enumerate(self._rules) if rule.target in (FindTarget.COMMENT, FindTarget.ALL)
        )
        self._non_comment_rules = tuple(
            (index, rule) for index, rule in enumerate(self._rules) if rule.target in (FindTarget.NON_COMMENT, FindTarget.ALL)
        )
        self._matches: list[list[FindRuleMatch]] = [[] for rule in self._rules]

    @property
    def enabled(self) -> bool:
        return bool(self._rules)

    def begin_search(self, has_error: bool) -> None:
        self._matches = [[] for rule in self._rules]
        if has_error and any(rule.target != FindTarget.ALL for rule in self._rules):
            raise ValueError("Cannot classify comment nodes: source has parse errors.")

    def search_node(self, node: Node, node_kind: SourceNodeKind, reader: SourceLineReader) -> None:
        rules = self._comment_rules if node_kind is SourceNodeKind.COMMENT else self._non_comment_rules
        if not rules:
            return
        lines = reader.read(node)
        text = "\n".join(line.text for line in lines)
        for index, rule in rules:
            self._match_rule(index, rule, lines, text)

    def _match_rule(self, index: int, rule: FindRule, lines: tuple[SourceLine, ...], text: str) -> None:
        """Collect the first match on each starting line for one eligible rule."""
        matched_lines: set[int] = set()
        for match in rule.pattern.finditer(text):
            start_line = text.count("\n", 0, match.start())
            if start_line in matched_lines:
                continue
            matched_lines.add(start_line)

            match_text = match.group(0)
            if rule.whole_line:
                last_character = max(match.start(), match.end() - 1)
                end_line = text.count("\n", 0, last_character)
                match_text = "\n".join(line.source_line_text for line in lines[start_line : end_line + 1])
            self._matches[index].append(FindRuleMatch(lines[start_line].line_number, match_text))

    def get_results(self) -> list[FindRuleResult]:
        return [
            FindRuleResult(rule.id, rule.title, tuple(self._matches[index]), rule.disable_lines)
            for index, rule in enumerate(self._rules)
        ]


_TAG_NAMES = "TODO|FIXME|REVIEW|HACK|XXX|NOTE"
_COMMENT_PREFIX = r"^[\s#/*!<>-]*"


@dataclass(frozen=True)
class CommentTagMatch:
    """Retain a tag location and its existing text representation."""

    tag: str
    text: str
    line: int
    display: str


class CommentTagExtractor(AbstractNodeSearcher):
    """Searches comments and docstrings for supported tags, one node at a time."""

    SECTION_TITLE = "Comment Tags"
    _colon_tag_re = re.compile(rf"{_COMMENT_PREFIX}({_TAG_NAMES})\s*:\s*(.+)", re.IGNORECASE)
    _space_tag_re = re.compile(rf"{_COMMENT_PREFIX}({_TAG_NAMES})\s+(.+)")

    def __init__(self, enabled: bool = True, disable_lines: bool = False) -> None:
        self._enabled = enabled
        self._disable_lines = disable_lines
        self._comment_tags: list[CommentTagMatch] = []

    @property
    def enabled(self) -> bool:
        return self._enabled

    def begin_search(self, has_error: bool) -> None:
        self._comment_tags = []

    def search_node(self, node: Node, node_kind: SourceNodeKind, reader: SourceLineReader) -> None:
        if not self._enabled or node_kind is not SourceNodeKind.COMMENT:
            return

        for line in reader.read(node):
            match = self._colon_tag_re.match(line.text) or self._space_tag_re.match(line.text)
            if match:
                tag = match.group(1)
                message = match.group(2)
                prefix = "" if self._disable_lines else f"L{line.line_number} - "
                text = message.strip()
                self._comment_tags.append(CommentTagMatch(tag, text, line.line_number, f"{prefix}{tag}: {text}"))

    def get_results(self) -> list[str]:
        return [match.display for match in self._comment_tags]

    def get_matches(self) -> list[CommentTagMatch]:
        return self._comment_tags.copy()
