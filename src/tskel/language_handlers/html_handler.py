"""HTML Tree-sitter handler for extension registration."""

import tree_sitter_html as tshtml

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


class HtmlHandler(LanguageHandler):
    """Handles .html, .htm, and .xhtml: extension registration only; no structural extraction."""

    EXTENSIONS = ('html', 'htm', 'xhtml')

    STYLE = LanguageStyle("html",
        source_language='html',
    )

    supports_class_relations = False

    def __init__(self) -> None:
        super().__init__(
            'html',
            tshtml.language,
            set(),
            set(),
            extensions=self.EXTENSIONS,
        )
