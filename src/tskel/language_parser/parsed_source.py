"""Native parsed-source context for caller-owned UTF-8 bytes."""

from dataclasses import dataclass

from tree_sitter import Tree

from ..language_handlers import LanguageHandler


@dataclass(frozen=True)
class ParsedSource:
    """Keep a native tree with its original UTF-8 bytes and matching handler."""

    source: bytes
    tree: Tree
    handler: LanguageHandler


def parse_source(source: bytes, handler: LanguageHandler) -> ParsedSource:
    """Parse caller-owned UTF-8 bytes once using the supplied handler's parser."""
    return ParsedSource(source, handler.get_parser().parse(source), handler)
