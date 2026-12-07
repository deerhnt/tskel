"""Match prepared content queries against parsed source values."""

from dataclasses import dataclass
import re

from tree_sitter import Node

from ..language_handlers import LanguageHandler


@dataclass(frozen=True)
class ContentQuery:
    """Represent one prepared literal or regular-expression query."""

    value: str
    expression: re.Pattern[str] | None = None

    def matches(self, text: str) -> bool:
        if self.expression is not None:
            return self.expression.search(text) is not None
        return self.value in text.casefold()


def parse_filter_query(value: str) -> ContentQuery:
    """Parse a plain filter value or a slash-delimited regular expression."""
    if not value:
        raise ValueError("content filter must be a non-empty string")
    if not value.startswith("/"):
        return ContentQuery(value.casefold())

    closing = _last_unescaped_slash(value)
    if closing == -1:
        return ContentQuery(value.casefold())

    pattern = value[1:closing]
    flags = value[closing + 1 :]
    if not pattern:
        raise ValueError("content regular expression must not be empty")
    if flags not in {"", "i"}:
        raise ValueError(f"unsupported content regular-expression flags: {flags!r}")
    expression_flags = re.IGNORECASE if flags == "i" else 0
    return ContentQuery(pattern, re.compile(pattern, expression_flags))


def parse_regexp_query(value: str) -> ContentQuery:
    """Compile a complete regular-expression value from --regexp."""
    if not value:
        raise ValueError("content regular expression must be a non-empty string")
    return ContentQuery(value, re.compile(value))


class ContentFilter:
    """Decide whether one parsed file contains a selected source value."""

    def __init__(self, handler: LanguageHandler, queries: tuple[ContentQuery, ...] = ()) -> None:
        self._handler = handler
        self._queries = queries

    def matches(self, root: Node, source: bytes) -> bool:
        if not self._queries:
            return True
        visited_docstrings: set[int] = set()
        pending = [(root, False)]
        while pending:
            node, inside_function = pending.pop()
            if self._matches_declaration(node, source, inside_function):
                return True
            if node.type in self._handler.comment_node_types and self._matches_text(source[node.start_byte:node.end_byte]):
                return True

            docstring = self._handler.get_docstring_content_node(node)
            if docstring is not None and docstring.id not in visited_docstrings:
                visited_docstrings.add(docstring.id)
                if self._matches_text(source[docstring.start_byte:docstring.end_byte]):
                    return True

            is_function = self._handler.is_function_node(node)
            pending.extend((child, inside_function or is_function) for child in reversed(node.named_children))
        return False

    def _matches_declaration(self, node: Node, source: bytes, inside_function: bool) -> bool:
        if self._handler.is_class_node(node) and self._handler.get_container_kind(node, source) == "class":
            name = self._handler.extract_name(node, source)
            return self._matches_text_value(name)
        if inside_function or not self._handler.is_function_node(node):
            return False
        name = self._handler.extract_name(node, source)
        return self._matches_text_value(name.rsplit(".", 1)[-1] if name else "")

    def _matches_text_value(self, value: str) -> bool:
        return bool(value) and any(query.matches(value) for query in self._queries)

    def _matches_text(self, value: bytes) -> bool:
        return self._matches_text_value(value.decode("utf-8", errors="replace"))


def _last_unescaped_slash(value: str) -> int:
    for index in range(len(value) - 1, 0, -1):
        if value[index] != "/":
            continue
        backslashes = 0
        position = index - 1
        while position >= 0 and value[position] == "\\":
            backslashes += 1
            position -= 1
        if backslashes % 2 == 0:
            return index
    return -1
