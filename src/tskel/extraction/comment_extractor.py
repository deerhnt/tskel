"""Comment scopes, normalization, and extraction from source nodes."""

from enum import Enum

from tree_sitter import Node


class CommentType(str, Enum):
    """Identifies the definition scope to which a documentation comment belongs."""

    GLOBAL = 'global'
    CLASS = 'class'
    METHOD = 'method'
    ALL = 'all'


def resolve_comment_types(
    include_comments: bool = False,
    comment_types: set[CommentType] | None = None,
) -> set[CommentType]:
    """Resolve comment scopes, giving an explicit set priority over the flag."""
    if comment_types is not None:
        return comment_types
    return {CommentType.ALL} if include_comments else set()


class CommentNormalizer:
    """Normalizes language comment delimiters into plain documentation lines."""

    def normalize(self, comment_text: str) -> list[str]:
        lines = comment_text.splitlines()
        normalized: list[str] = []

        for index, line in enumerate(lines):
            text = line.strip()
            if index == 0:
                text = self._remove_prefix(text, ("/**", "/*", "<!--", '"""', "'''"))
            if index == len(lines) - 1:
                text = self._remove_suffix(text, ("*/", "-->", '"""', "'''"))
            text = self._remove_prefix(text, ("//", "#", "--", "*"))
            text = text.strip()
            if text:
                normalized.append(text)

        return normalized

    def _remove_prefix(self, text: str, prefixes: tuple[str, ...]) -> str:
        for prefix in prefixes:
            if text.startswith(prefix):
                return text[len(prefix) :].lstrip()
        return text

    def _remove_suffix(self, text: str, suffixes: tuple[str, ...]) -> str:
        for suffix in suffixes:
            if text.endswith(suffix):
                return text[: -len(suffix)].rstrip()
        return text


class CommentExtractor:
    """Collects contiguous comments immediately preceding an AST definition."""

    def __init__(self, comment_node_types: set[str] | None = None, normalizer: CommentNormalizer | None = None) -> None:
        self._comment_node_types = comment_node_types or {"comment"}
        self._normalizer = normalizer if normalizer is not None else CommentNormalizer()

    def extract(self, node: Node, source: bytes, indent: int) -> list[str]:
        return self._format_comment_lines(self.extract_lines(node, source), indent)

    def extract_lines(self, node: Node, source: bytes) -> list[str]:
        """Normalize preceding documentation without applying any output syntax."""
        comment_nodes: list[Node] = []
        previous = node.prev_sibling
        while previous is not None and previous.type in self._comment_node_types:
            comment_nodes.append(previous)
            previous = previous.prev_sibling

        comment_lines: list[str] = []
        for comment_node in reversed(comment_nodes):
            comment_text = self._get_text(comment_node, source)
            comment_lines.extend(self._normalizer.normalize(comment_text))
        return comment_lines

    def format_text(self, text: str, indent: int) -> list[str]:
        return self._format_comment_lines(self.normalize_text(text), indent)

    def normalize_text(self, text: str) -> list[str]:
        """Detach documentation content without selecting a comment syntax."""
        return self._normalizer.normalize(text)

    def _format_comment_lines(self, comment_lines: list[str], indent: int) -> list[str]:
        if not comment_lines:
            return []

        prefix = "  " * indent
        if len(comment_lines) <= 2:
            return [f"{prefix}// {line}" for line in comment_lines]

        return [f"{prefix}/*", *(f"{prefix}  {line}" for line in comment_lines), f"{prefix}*/"]

    def _get_text(self, node: Node, source: bytes) -> str:
        return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")
