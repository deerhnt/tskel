"""Public API for the tree-sitter context generator src package."""

import sys as _sys
from importlib.machinery import ModuleSpec as _ModuleSpec
from importlib.util import module_from_spec as _module_from_spec

from .extraction.find_rules import CommentTagExtractor
from .extraction.comment_extractor import CommentType
from .output.outline_formatter import OutlineFormatter
from .renderers.output_renderer import OutputRenderer
from .language_handlers import (
    create_handler,
    CHandler,
    CppHandler,
    CSharpHandler,
    CssHandler,
    ElixirHandler,
    GoHandler,
    HtmlHandler,
    JavaHandler,
    JavaScriptHandler,
    KotlinHandler,
    LanguageHandler,
    LuaHandler,
    PhpHandler,
    PythonHandler,
    RubyHandler,
    RustHandler,
    ScalaHandler,
    SwiftHandler,
    TsxHandler,
    TypeScriptHandler,
)
from .extraction.source_analyzer import SourceAnalyzer
from .language_parser.parsed_source import ParsedSource, parse_source
from .extraction.result import ExtractionResult
from .extraction.ast_walker import AstWalker
from .integration.api import create_generator, generate_from_args
from .arguments import CliHelpRequested, parse_configuration
from .integration.extensions import OutputTransform, ExtractionTransform
from .configuration import GeneratorConfig, Segment
from .process.file_processor import FileProcessor
from .extraction.structure_extractor import StructureExtractor
from .models import FileStructure
from .process.context_generator import ContextGenerator
from .output.generation_result import GenerationResult, PartitionDocument

__all__ = [
    'parse_configuration',
    'generate_from_args',
    'CliHelpRequested',
    'ExtractionTransform',
    'OutputTransform',
    'ParsedSource',
    'SourceAnalyzer',
    'parse_source',
    'create_handler',
    'create_generator',
    'GeneratorConfig',
    'Segment',
    'PartitionDocument',
    'StructureExtractor',
    'FileStructure',
    'LanguageHandler',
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
    'AstWalker',
    'CommentTagExtractor',
    'CommentType',
    'OutlineFormatter',
    'OutputRenderer',
    'FileProcessor',
    'ContextGenerator',
    'ExtractionResult',
    'GenerationResult',
]


# Supported submodule imports must share globals with their implementations.
_SUPPORTED_MODULES = {
    'api': 'integration.api',
    'analysis': 'extraction.source_analyzer',
    'extensions': 'integration.extensions',
    'ast_walker': 'extraction.ast_walker',
    'structure_extractor': 'extraction.structure_extractor',
    'comment_extractor': 'extraction.comment_extractor',
    'comment_types': 'extraction.comment_extractor',
    'find_rules': 'extraction.find_rules',
    'find_extractor': 'extraction.find_rules',
    'source_nodes': 'language_parser.source_nodes',
    'language_syntax': 'language_parser.language_syntax',
    'language_styles': 'language_parser.language_styles',
    'file_processor': 'process.file_processor',
    'context_generator': 'process.context_generator',
    'processor': 'process.context_generator',
    'languages': 'language_handlers',
}
for _name, _path in _SUPPORTED_MODULES.items():
    _module = _sys.modules[f'{__name__}.{_path}']
    _sys.modules[f'{__name__}.{_name}'] = _module
    globals()[_name] = _module

# Handler submodules must not load a second set of classes under the supported name.
_handler_prefix = f'{__name__}.language_handlers.'
for _name, _module in tuple(_sys.modules.items()):
    if _name.startswith(_handler_prefix):
        _suffix = _name[len(_handler_prefix):]
        if _suffix == 'language_handler':
            _suffix = 'languages'
        _sys.modules[f'{__name__}.languages.{_suffix}'] = _module
languages.languages = _sys.modules[f'{__name__}.language_handlers.language_handler']

# Supported generation imports need a namespace, not a source directory.
generation = _module_from_spec(_ModuleSpec(f'{__name__}.generation', None, is_package=True))
_sys.modules[generation.__name__] = generation
_sys.modules[f'{__name__}.generation.processor'] = processor
generation.processor = processor
_sys.modules[f'{__name__}.generation.context_generator'] = processor
generation.context_generator = processor
_sys.modules[f'{__name__}.generation.result'] = _sys.modules[f'{__name__}.output.generation_result']
generation.result = _sys.modules[f'{__name__}.output.generation_result']
_sys.modules[f'{__name__}.generation.file_processor'] = _sys.modules[f'{__name__}.file_processor']
generation.file_processor = _sys.modules[f'{__name__}.file_processor']

_extraction = _sys.modules[f'{__name__}.extraction']
_sys.modules[f'{__name__}.extraction.find_extractor'] = find_rules
_extraction.find_extractor = find_rules
_sys.modules[f'{__name__}.extraction.source_nodes'] = source_nodes
_extraction.source_nodes = source_nodes
