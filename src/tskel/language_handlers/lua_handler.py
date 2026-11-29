"""Lua-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_lua as tslua

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


class LuaHandler(LanguageHandler):
    """Handles .lua: named functions and table/colon methods without synthetic classes."""

    EXTENSIONS = ('lua',)

    LITERAL_IMPORT_PATTERN = '\\s*require\\s*(?:\\(\\s*)?["\']([^"\']+)["\']\\s*\\)?\\s*'

    STYLE = LanguageStyle(
        "lua", "function ",
        comment_prefix="--",
        source_language='lua',
    )

    supports_class_relations = False

    def __init__(self) -> None:
        super().__init__(
            'lua',
            tslua.language,
            set(),
            {'function_declaration'},
        )

    def get_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Read require calls with literal module arguments only."""
        if node.type in self._CALLS:
            return self._literal_import_bindings(node, source)
        return []
