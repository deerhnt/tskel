"""Protect external imports while implementations live in focused packages."""

import importlib
import inspect
from pathlib import Path
import pickle
import subprocess
import sys

import pytest

import tskel


MODULE_PATHS = (
    ('api', 'integration.api', 'create_generator'),
    ('analysis', 'extraction.source_analyzer', 'SourceAnalyzer'),
    ('extensions', 'integration.extensions', 'OutputTransform'),
    ('ast_walker', 'extraction.ast_walker', 'AstWalker'),
    ('structure_extractor', 'extraction.structure_extractor', 'StructureExtractor'),
    ('comment_extractor', 'extraction.comment_extractor', 'CommentExtractor'),
    ('find_extractor', 'extraction.find_rules', 'FindRuleExtractor'),
    ('find_rules', 'extraction.find_rules', 'FindRuleExtractor'),
    ('source_nodes', 'language_parser.source_nodes', 'SourceNodeSearch'),
    ('language_syntax', 'language_parser.language_syntax', 'LanguageSyntax'),
    ('language_styles', 'language_parser.language_styles', 'LanguageStyle'),
    ('processor', 'process.context_generator', 'ContextGenerator'),
    ('comment_types', 'extraction.comment_extractor', 'CommentType'),
)


# Request: Reorganize implementations -> supported imports must still identify one module.
@pytest.mark.parametrize(('supported', 'canonical', 'symbol'), MODULE_PATHS)
def test_supported_import_shares_canonical_implementation(supported, canonical, symbol):
    original = importlib.import_module('tskel.' + supported)
    implementation = importlib.import_module('tskel.' + canonical)
    assert original is implementation
    assert getattr(tskel, supported) is implementation
    assert getattr(original, symbol).__module__ == 'tskel.' + canonical
    assert Path(implementation.__file__) == Path(tskel.__file__).parent.joinpath(*canonical.split('.')).with_suffix('.py')
    assert not (Path(tskel.__file__).parent / (supported + '.py')).exists()


# Request: Preserve supported consumers -> saved class references resolve through public paths.
@pytest.mark.parametrize(('supported', 'canonical', 'symbol'), MODULE_PATHS[1:])
def test_serialized_class_reference_keeps_type_identity(supported, canonical, symbol):
    reference = f'ctskel.{supported}\n{symbol}\n.'.encode('ascii')
    expected = getattr(importlib.import_module('tskel.' + canonical), symbol)
    assert pickle.loads(reference) is expected


@pytest.mark.parametrize('path', ('analysis', 'extraction.source_analyzer', 'language_parser.parsed_source'))
def test_native_parse_exports_keep_identity_through_supported_analysis_imports(path):
    module = importlib.import_module('tskel.' + path)
    assert module.ParsedSource is tskel.ParsedSource
    assert module.parse_source is tskel.parse_source
    assert module.ParsedSource.__module__ == 'tskel.language_parser.parsed_source'
    assert module.parse_source.__module__ == 'tskel.language_parser.parsed_source'
    for name in ('ParsedSource', 'parse_source'):
        reference = f'ctskel.{path}\n{name}\n.'.encode('ascii')
        assert pickle.loads(reference) is getattr(tskel, name)


@pytest.mark.parametrize('path', ('source_nodes', 'extraction.source_nodes', 'language_parser.source_nodes'))
def test_source_node_utilities_keep_import_and_serialization_identity(path):
    implementation = importlib.import_module('tskel.language_parser.source_nodes')
    supported = importlib.import_module('tskel.' + path)
    assert supported is implementation
    assert tskel.extraction.source_nodes is implementation
    assert not (Path(tskel.__file__).parent / 'extraction' / 'source_nodes.py').exists()
    for name in ('SourceNodeKind', 'SourceLine', 'SourceLineReader', 'AbstractNodeSearcher', 'SourceNodeSearch'):
        owner = getattr(implementation, name)
        assert owner.__module__ == 'tskel.language_parser.source_nodes'
        reference = f'ctskel.{path}\n{name}\n.'.encode('ascii')
        assert pickle.loads(reference) is owner


@pytest.mark.parametrize('path', ('file_processor', 'generation.file_processor', 'process.file_processor'))
def test_file_input_module_lives_in_process_with_supported_imports(path):
    implementation = importlib.import_module('tskel.process.file_processor')
    supported = importlib.import_module('tskel.' + path)
    root = Path(tskel.__file__).parent
    assert supported is implementation
    assert Path(implementation.__file__) == root / 'process' / 'file_processor.py'
    assert tskel.generation.file_processor is implementation
    for name in ('FileProcessor', 'FileCollector', 'SourcePathFilter', 'GitIgnoreMatcher'):
        owner = getattr(implementation, name)
        module = 'file_processor' if name == 'FileProcessor' else 'file_collector'
        assert owner is getattr(importlib.import_module(f'tskel.process.{module}'), name)
        assert owner.__module__ == f'tskel.process.{module}'
        reference = f'ctskel.{path}\n{name}\n.'.encode('ascii')
        assert pickle.loads(reference) is owner


@pytest.mark.parametrize('path', ('processor', 'context_generator', 'generation.processor', 'generation.context_generator', 'process.context_generator'))
def test_generator_paths_share_module_globals_and_result_types(path):
    implementation = importlib.import_module('tskel.process.context_generator')
    supported = importlib.import_module('tskel.' + path)
    assert supported is implementation
    assert tskel.generation.processor is implementation
    for name in ('ContextGenerator', 'GenerationResult', 'PartitionDocument'):
        assert getattr(supported, name) is getattr(tskel, name)
        reference = f'ctskel.{path}\n{name}\n.'.encode('ascii')
        assert pickle.loads(reference) is getattr(tskel, name)


@pytest.mark.parametrize('module_name', (
    'language_handler', 'ecmascript_handler', 'python_handler', 'javascript_handler',
    'php_handler', 'java_handler', 'typescript_handler', 'tsx_handler', 'html_handler',
    'css_handler', 'c_handler', 'cpp_handler', 'c_sharp_handler', 'elixir_handler',
    'go_handler', 'kotlin_handler', 'lua_handler', 'ruby_handler', 'rust_handler',
    'scala_handler', 'swift_handler',
))
def test_handler_package_rename_keeps_one_implementation_and_saved_types(module_name):
    canonical = importlib.import_module('tskel.language_handlers.' + module_name)
    original_name = 'languages' if module_name == 'language_handler' else module_name
    original = importlib.import_module('tskel.languages.' + original_name)
    assert original is canonical
    assert tskel.languages is tskel.language_handlers
    assert getattr(tskel.languages, original_name) is canonical
    assert canonical.__file__ == str(Path(tskel.__file__).parent / 'language_handlers' / (module_name + '.py'))
    own_classes = [value for _name, value in inspect.getmembers(canonical, inspect.isclass)
                   if value.__module__ == canonical.__name__]
    assert own_classes
    for owner in own_classes:
        reference = f'ctskel.languages.{original_name}\n{owner.__name__}\n.'.encode('ascii')
        assert pickle.loads(reference) is owner


@pytest.mark.parametrize(('name', 'module'), (
    ('CliOverrides', 'models'),
    ('GeneratorConfig', 'models'),
    ('ConfigurationLoader', 'loader'),
    ('ConfigurationError', 'validation'),
))
def test_configuration_exports_preserve_saved_references(name, module):
    implementation = importlib.import_module(f'tskel.configuration.{module}')
    owner = getattr(implementation, name)
    assert getattr(tskel.configuration, name) is owner
    reference = f'ctskel.configuration\n{name}\n.'.encode('ascii')
    assert pickle.loads(reference) is owner


def test_generation_namespace_needs_no_source_directory():
    root = Path(tskel.__file__).parent
    assert (root / 'process' / 'context_generator.py').is_file()
    assert (root / 'output' / 'generation_result.py').is_file()
    assert not (root / 'generation').exists()
    namespace = importlib.import_module('tskel.generation')
    assert namespace is tskel.generation
    assert namespace.__package__ == 'tskel.generation'
    assert namespace.__path__ == []
    assert importlib.util.find_spec('tskel.generation') is namespace.__spec__
    assert namespace.__spec__.submodule_search_locations == []


def test_generation_namespace_supports_direct_imports_in_isolated_process(tmp_path):
    program = '''from tskel.generation.context_generator import ContextGenerator
from tskel.generation.processor import ContextGenerator as SupportedGenerator
from tskel.generation.file_processor import FileProcessor
from tskel.generation.result import GenerationResult
from tskel.context_generator import ContextGenerator as CanonicalGenerator
from tskel.output.generation_result import GenerationResult as CanonicalResult
from tskel import create_generator
assert ContextGenerator is SupportedGenerator is CanonicalGenerator
assert GenerationResult is CanonicalResult
assert isinstance(create_generator().generate_with_report(["."]), GenerationResult)
'''
    completed = subprocess.run(
        [sys.executable, '-I', '-c', program], cwd=tmp_path,
        capture_output=True, text=True, encoding='utf-8',
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == completed.stderr == ''
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('path', ('generation.result', 'output.generation_result'))
def test_generation_result_records_keep_identity_and_serialization(path):
    module = importlib.import_module('tskel.' + path)
    canonical = importlib.import_module('tskel.output.generation_result')
    assert module is canonical
    for name in ('GenerationResult', 'PartitionDocument'):
        assert getattr(module, name) is getattr(tskel, name)
        assert getattr(module, name).__module__ == 'tskel.output.generation_result'
        reference = f'ctskel.{path}\n{name}\n.'.encode('ascii')
        assert pickle.loads(reference) is getattr(tskel, name)


@pytest.mark.parametrize('path', ('analysis', 'file_processor', 'generation.file_processor', 'extraction.result'))
def test_extraction_result_paths_keep_identity_and_serialization(path):
    module = importlib.import_module('tskel.' + path)
    assert module.ExtractionResult is tskel.ExtractionResult
    reference = f'ctskel.{path}\nExtractionResult\n.'.encode('ascii')
    assert pickle.loads(reference) is tskel.ExtractionResult


def test_comment_scopes_keep_explicit_set_precedence_through_supported_import():
    from tskel.comment_types import CommentType, resolve_comment_types
    from tskel.extraction.comment_extractor import CommentType as CanonicalCommentType

    assert CommentType is CanonicalCommentType
    scopes = set()
    assert resolve_comment_types(True, scopes) is scopes
    assert resolve_comment_types(True) == {CommentType.ALL}
    assert resolve_comment_types(False) == set()


# Request: Make the new layout usable externally -> direct canonical imports work in isolation.
def test_canonical_modules_support_external_generation(tmp_path):
    program = '''from tskel.language_parser.language_syntax import LanguageSyntax
from tskel.language_parser.language_styles import LanguageStyle
from tskel.language_parser.source_nodes import SourceNodeSearch, SourceLineReader
from tskel.language_parser.parsed_source import ParsedSource, parse_source
from tskel.extraction.source_analyzer import SourceAnalyzer
from tskel.integration.api import create_generator, generate_from_args
from tskel.integration.extensions import ExtractionTransform, OutputTransform
from tskel.extraction.structure_extractor import StructureExtractor
from tskel.file_processor import FileProcessor
from tskel.context_generator import ContextGenerator
from tskel.output.generation_result import GenerationResult
from tskel.language_handlers import PythonHandler
from tskel import create_handler
handler = create_handler("py")
assert type(handler) is PythonHandler
assert isinstance(handler, LanguageSyntax)
assert isinstance(handler.STYLE, LanguageStyle)
parsed = parse_source(b"class External: pass\\n", handler)
assert isinstance(parsed, ParsedSource)
assert SourceLineReader(parsed.source).read(parsed.tree.root_node)[0].line_number == 1
SourceNodeSearch(handler, ()).search(parsed.tree.root_node, SourceLineReader(parsed.source), False)
structure = StructureExtractor(handler, comment_types=set()).extract(parsed.tree.root_node, parsed.source)
assert structure.classes[0].name == "External"
assert SourceAnalyzer(handler).analyze(parsed).class_names == ["External"]
generator = create_generator()
assert isinstance(generator, ContextGenerator)
assert isinstance(generator.generate_with_report(["."]), GenerationResult)
'''
    completed = subprocess.run(
        [sys.executable, '-I', '-c', program], cwd=tmp_path,
        capture_output=True, text=True, encoding='utf-8',
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == completed.stderr == ''
    assert list(tmp_path.iterdir()) == []
