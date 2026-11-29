"""Language handlers, grammar interpretation, and declaration styles.

Public handler exports remain available here; syntax and styles use direct imports.
"""

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler
from .c_handler import CHandler
from .c_sharp_handler import CSharpHandler
from .cpp_handler import CppHandler
from .css_handler import CssHandler
from .elixir_handler import ElixirHandler
from .go_handler import GoHandler
from .html_handler import HtmlHandler
from .java_handler import JavaHandler
from .javascript_handler import JavaScriptHandler
from .kotlin_handler import KotlinHandler
from .lua_handler import LuaHandler
from .php_handler import PhpHandler
from .python_handler import PythonHandler
from .ruby_handler import RubyHandler
from .rust_handler import RustHandler
from .scala_handler import ScalaHandler
from .swift_handler import SwiftHandler
from .tsx_handler import TsxHandler
from .typescript_handler import TypeScriptHandler

HANDLER_CLASSES: tuple[type[LanguageHandler], ...] = (
    PythonHandler,
    JavaScriptHandler,
    PhpHandler,
    JavaHandler,
    TypeScriptHandler,
    TsxHandler,
    HtmlHandler,
    CssHandler,
    CHandler,
    CppHandler,
    CSharpHandler,
    ElixirHandler,
    GoHandler,
    KotlinHandler,
    LuaHandler,
    RubyHandler,
    RustHandler,
    ScalaHandler,
    SwiftHandler,
)


_STYLES = {handler.STYLE.name: handler.STYLE for handler in HANDLER_CLASSES}
LANGUAGE_STYLES = {style.source_language: style.name for style in _STYLES.values()}
STYLE_NAMES = ("auto", "simple", *sorted(_STYLES))


def select_style(style: str, language: str) -> LanguageStyle:
    """Resolve auto using the selected language's registered style."""
    if style not in STYLE_NAMES:
        raise ValueError("Unknown language style: " + style)
    return _STYLES[LANGUAGE_STYLES[language] if style == "auto" else style]


def create_handler(extension: str) -> LanguageHandler:
    """Create only the handler owning a registered extension, ignoring case and dots."""
    normalized = extension.strip().lstrip(".").lower()
    for handler_class in HANDLER_CLASSES:
        if normalized in handler_class.EXTENSIONS:
            return handler_class()
    raise ValueError(f"Unsupported language extension: {extension!r}.")


def create_default_handlers() -> list[LanguageHandler]:
    """Instantiate the default registered language handlers."""
    return [handler_cls() for handler_cls in HANDLER_CLASSES]


__all__ = [
    'LanguageHandler',
    'LanguageStyle',
    'LANGUAGE_STYLES',
    'STYLE_NAMES',
    'select_style',
    'HANDLER_CLASSES',
    'create_default_handlers',
    'create_handler',
    'PythonHandler',
    'JavaScriptHandler',
    'PhpHandler',
    'JavaHandler',
    'TypeScriptHandler',
    'TsxHandler',
    'HtmlHandler',
    'CssHandler',
    'CHandler',
    'CppHandler',
    'CSharpHandler',
    'ElixirHandler',
    'GoHandler',
    'KotlinHandler',
    'LuaHandler',
    'RubyHandler',
    'RustHandler',
    'ScalaHandler',
    'SwiftHandler',
]
