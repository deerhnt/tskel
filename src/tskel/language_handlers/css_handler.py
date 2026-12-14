"""CSS Tree-sitter handler for extension registration."""

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


class CssHandler(LanguageHandler):
    """Handles .css: extension registration only; no structural extraction."""

    EXTENSIONS = ('css',)
    GRAMMAR_MODULE = "tree_sitter_css"
    OPTIONAL_GRAMMAR = True

    STYLE = LanguageStyle("css",
        source_language='css',
    )

    _import_types = {'import_statement'}
    supports_class_relations = False

    def __init__(self) -> None:
        super().__init__('css', set(), set())
