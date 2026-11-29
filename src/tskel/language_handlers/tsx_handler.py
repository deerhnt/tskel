"""TSX-specific Tree-sitter extraction behavior."""

from dataclasses import replace

import tree_sitter_typescript as tstypescript

from .typescript_handler import TypeScriptHandler


class TsxHandler(TypeScriptHandler):
    """Handles .tsx using the TSX grammar variant."""

    EXTENSIONS = ('tsx',)

    STYLE = replace(TypeScriptHandler.STYLE, name="tsx", source_language="tsx")

    def __init__(self) -> None:
        super().__init__('tsx', tstypescript.language_tsx)
