"""Protect the import paths used by independent analysis and generation programs."""

import importlib
import inspect
import subprocess
import sys

import pytest

import tskel


PUBLIC_IMPORTS = (
    ('tskel.language_parser.parsed_source', 'ParsedSource'),
    ('tskel.language_parser.parsed_source', 'parse_source'),
    ('tskel.extraction.source_analyzer', 'SourceAnalyzer'),
    ('tskel.analysis', 'ParsedSource'),
    ('tskel.analysis', 'SourceAnalyzer'),
    ('tskel.analysis', 'parse_source'),
    ('tskel.analysis', 'ExtractionResult'),
    ('tskel.file_processor', 'ExtractionResult'),
    ('tskel.file_processor', 'FileProcessor'),
    ('tskel.api', 'create_generator'),
    ('tskel.api', 'generate_from_args'),
    ('tskel.arguments', 'parse_configuration'),
    ('tskel.arguments', 'CliHelpRequested'),
    ('tskel.extensions', 'ExtractionTransform'),
    ('tskel.extensions', 'OutputTransform'),
    ('tskel.configuration', 'GeneratorConfig'),
    ('tskel.processor', 'ContextGenerator'),
    ('tskel.processor', 'GenerationResult'),
    ('tskel.processor', 'PartitionDocument'),
    ('tskel.structure_extractor', 'StructureExtractor'),
    ('tskel.models', 'FileStructure'),
    ('tskel.ast_walker', 'AstWalker'),
    ('tskel.file_processor', 'AstWalker'),
    ('tskel.find_extractor', 'CommentTagExtractor'),
    ('tskel.find_rules', 'CommentTagExtractor'),
    ('tskel.comment_types', 'CommentType'),
    ('tskel.output.outline_formatter', 'OutlineFormatter'),
    ('tskel.renderers.output_renderer', 'OutputRenderer'),
    ('tskel.language_handlers', 'create_handler'),
    ('tskel.language_handlers', 'LanguageHandler'),
    ('tskel.languages', 'create_handler'),
    ('tskel.languages', 'LanguageHandler'),
) + tuple((module_name, name)
          for module_name in ('tskel.languages', 'tskel.language_handlers')
          for name in (
    'CHandler', 'CppHandler', 'CSharpHandler', 'CssHandler', 'ElixirHandler',
    'GoHandler', 'HtmlHandler', 'JavaHandler', 'JavaScriptHandler', 'KotlinHandler',
    'LuaHandler', 'PhpHandler', 'PythonHandler', 'RubyHandler', 'RustHandler',
    'ScalaHandler', 'SwiftHandler', 'TsxHandler', 'TypeScriptHandler',
))


# Request: Guarantee public access -> root and documented submodule imports share objects.
@pytest.mark.parametrize(('module_name', 'name'), PUBLIC_IMPORTS)
def test_public_import_refers_to_supported_submodule(module_name, name):
    assert name in tskel.__all__
    assert getattr(tskel, name) is getattr(importlib.import_module(module_name), name)


# Request: Guarantee extension access -> contracts remain abstract with one required method.
@pytest.mark.parametrize('name', ('ExtractionTransform', 'OutputTransform'))
def test_extension_contract_has_one_required_transform(name):
    contract = getattr(tskel, name)
    assert inspect.isabstract(contract)
    assert contract.__abstractmethods__ == frozenset({'transform'})
    with pytest.raises(TypeError):
        contract()


# Request: Guarantee caller access -> documented parameter names support keyword calls.
def test_analysis_entry_points_accept_documented_keywords():
    handler = tskel.create_handler(extension='py')
    parsed = tskel.parse_source(source=b'class KeywordSource: pass\n', handler=handler)
    result = tskel.SourceAnalyzer(handler=handler, extract_structure=True).analyze(
        parsed=parsed, source_name='buffer.py',
    )
    assert result.file_name == 'buffer.py'
    assert result.structure.classes[0].name == 'KeywordSource'


# Request: Unify output extension names -> every public generation entry uses the same keyword.
@pytest.mark.parametrize('name', ('create_generator', 'generate_from_args', 'ContextGenerator', 'main'))
def test_generation_entry_exposes_output_transform(name):
    from tskel import cli

    entry = cli.main if name == 'main' else getattr(tskel, name)
    parameter = inspect.signature(entry).parameters['output_transform']
    assert parameter.default is None


# Request: Publish reusable modules -> imports work outside the checkout without PYTHONPATH.
@pytest.mark.parametrize('program', (
    '''from tskel.analysis import ParsedSource, SourceAnalyzer, parse_source
from tskel.languages import create_handler
handler = create_handler("py")
parsed = parse_source(b"class External: pass\\n", handler)
result = SourceAnalyzer(handler, extract_structure=True).analyze(parsed)
assert isinstance(parsed, ParsedSource)
assert result.structure.classes[0].name == "External"
''',
    '''from tskel.api import create_generator, generate_from_args
from tskel.arguments import parse_configuration, CliHelpRequested
from tskel.cli import main
from tskel.extensions import ExtractionTransform, OutputTransform
from tskel.output.report import ReportBuilder
from tskel.file_processor import SourcePathFilter
assert SourcePathFilter(globs=["*.py"], disable_excludes_default=True).is_relative_path_allowed("src/item.py")
assert not SourcePathFilter(globs=["*.py"], disable_excludes_default=True).is_relative_path_allowed("lib/item.js")
from tskel import OutlineFormatter, OutputRenderer
from tskel.renderers.text_output_renderer import TextOutputRenderer
from tskel.renderers.json_output_renderer import JsonOutputRenderer
from tskel.renderers.diagram_output_renderer import DiagramOutputRenderer
from tskel.output.diagram_notation import DiagramNotation, PlantUmlNotation, MermaidNotation
from tskel.relation.relation_models import RelationConfigure
assert all(issubclass(renderer, OutputRenderer) for renderer in (
    TextOutputRenderer, JsonOutputRenderer, DiagramOutputRenderer))
assert issubclass(PlantUmlNotation, DiagramNotation)
assert issubclass(MermaidNotation, DiagramNotation)
assert OutlineFormatter().format_body([], [], [], [], RelationConfigure(), [])
assert callable(main) and callable(generate_from_args)
generator = create_generator(report_builder=ReportBuilder())
assert generator.generate_with_report(["."]).processed_file_count == 0
try:
    parse_configuration(["--help"])
except CliHelpRequested as error:
    assert "--output" in error.help_text
else:
    raise AssertionError("Help must raise the public help exception")
''',
), ids=('native_tree', 'cli_generation'))
def test_installed_modules_work_in_isolated_process(program, tmp_path):
    completed = subprocess.run(
        [sys.executable, '-I', '-c', program], cwd=tmp_path,
        capture_output=True, text=True, encoding='utf-8',
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == ''
    assert completed.stderr == ''
    assert list(tmp_path.iterdir()) == []
