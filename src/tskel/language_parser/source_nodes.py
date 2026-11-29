from abc import ABC, abstractmethod
from bisect import bisect_right
from dataclasses import dataclass
from enum import Enum

from tree_sitter import Node

from ..language_handlers.language_handler import LanguageHandler


class SourceNodeKind(Enum):
    COMMENT = "comment"
    NON_COMMENT = "non_comment"


@dataclass(frozen=True)
class SourceLine:
    line_number: int
    text: str
    source_line_text: str


class SourceLineReader:
    """Caches physical source lines separately for each searched syntax node."""

    def __init__(self, source: bytes) -> None:
        self._source = source
        self._line_starts: list[int] | None = None
        self._lines: dict[int, tuple[SourceLine, ...]] = {}

    def read(self, node: Node) -> tuple[SourceLine, ...]:
        """Decode a node once and retain its original one-based line positions."""
        if node.id not in self._lines:
            self._lines[node.id] = self._decode_node(node)
        return self._lines[node.id]

    def _decode_node(self, node: Node) -> tuple[SourceLine, ...]:
        """Decode a node's physical lines while lazily indexing source line starts."""
        if self._line_starts is None:
            self._line_starts = [0] + [index + 1 for index, value in enumerate(self._source) if value == 10]
        raw_lines = self._source[node.start_byte : node.end_byte].split(b"\n")
        if raw_lines[-1] == b"":
            raw_lines.pop()
        first_line = bisect_right(self._line_starts, node.start_byte)
        line_start_byte = node.start_byte
        lines: list[SourceLine] = []
        for offset, raw_line in enumerate(raw_lines):
            lines.append(self._read_source_line(first_line + offset, raw_line, line_start_byte, offset == 0))
            line_start_byte += len(raw_line) + 1
        return tuple(lines)

    def _read_source_line(self, number: int, raw_line: bytes, start_byte: int, first: bool) -> SourceLine:
        """Pair node-local text with the complete original physical source line."""
        source_start = self._source.rfind(b"\n", 0, start_byte) + 1 if first else start_byte
        source_end = self._source.find(b"\n", start_byte)
        if source_end == -1:
            source_end = len(self._source)
        return SourceLine(
            number,
            raw_line.removesuffix(b"\r").decode("utf-8", errors="replace"),
            self._source[source_start:source_end].removesuffix(b"\r").decode("utf-8", errors="replace"),
        )


class AbstractNodeSearcher(ABC):
    """Defines the per-file and per-node contract for syntax searchers."""

    @property
    @abstractmethod
    def enabled(self) -> bool:
        """Return whether this searcher should receive nodes."""

    @abstractmethod
    def begin_search(self, has_error: bool) -> None:
        """Reset per-file state and validate source-level search constraints."""

    @abstractmethod
    def search_node(self, node: Node, node_kind: SourceNodeKind, reader: SourceLineReader) -> None:
        """Search one classified node and retain any results."""


class SourceNodeSearch:
    """Classifies eligible nodes and dispatches each directly to enabled searchers."""

    def __init__(self, handler: LanguageHandler, searchers: tuple[AbstractNodeSearcher, ...]) -> None:
        self._handler = handler
        self._comment_node_types = handler.comment_node_types
        self._searchers = searchers

    def search(self, root: Node, reader: SourceLineReader, has_error: bool) -> None:
        """Dispatch each selected node before traversing to the next one."""
        for searcher in self._searchers:
            searcher.begin_search(has_error)
        active_searchers = tuple(searcher for searcher in self._searchers if searcher.enabled)
        if not active_searchers:
            return

        comment_ids, ancestors, docstring_parent_ids = self._classify_sources(root)
        pending = list(reversed(root.children))
        while pending:
            node = pending.pop()
            if node.start_byte == node.end_byte:
                continue
            if node.id in ancestors:
                if node.id in docstring_parent_ids:
                    children = [child for child in node.children if child.id in comment_ids or child.id in ancestors]
                    pending.extend(reversed(children))
                else:
                    pending.extend(reversed(node.children))
                continue
            node_kind = SourceNodeKind.COMMENT if node.id in comment_ids else SourceNodeKind.NON_COMMENT
            for searcher in active_searchers:
                searcher.search_node(node, node_kind, reader)

    def _classify_sources(self, root: Node) -> tuple[set[int], set[int], set[int]]:
        comment_ids: set[int] = set()
        ancestors: set[int] = set()
        docstring_parent_ids: set[int] = set()
        pending = [root]
        while pending:
            node = pending.pop()
            if node.start_byte == node.end_byte:
                continue
            if node.type in self._comment_node_types:
                comment_ids.add(node.id)
                self._record_source_ancestors(node, ancestors)
                continue

            docstring_content_node = self._handler.get_docstring_content_node(node)
            if (
                docstring_content_node is not None
                and docstring_content_node.start_byte < docstring_content_node.end_byte
            ):
                comment_ids.add(docstring_content_node.id)
                self._record_source_ancestors(docstring_content_node, ancestors)
                if docstring_content_node.parent is not None:
                    docstring_parent_ids.add(docstring_content_node.parent.id)

            pending.extend(reversed(node.children))
        return comment_ids, ancestors, docstring_parent_ids

    def _record_source_ancestors(self, node: Node, ancestors: set[int]) -> None:
        parent = node.parent
        while parent is not None and parent.id not in ancestors:
            ancestors.add(parent.id)
            parent = parent.parent
