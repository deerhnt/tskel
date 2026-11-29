"""Exercise the public analysis and generation entry points using real trees and extraction stages."""

from dataclasses import asdict
from unittest.mock import patch

import pytest

import tskel
from tskel import FileProcessor, PythonHandler
from tskel.relation.relation_models import RelationConfigure


def _public(name):
    assert hasattr(tskel, name), f"Public analysis or generation entry point missing: {name}"
    return getattr(tskel, name)


# Request: Reuse tree-sitter objects -> carry original bytes, tree, and handler.
def test_parse_source_retains_native_tree():
    handler = PythonHandler()
    source = 'class Café:\n def run(self, value: int = 1) -> str: pass\n'.encode('utf-8')
    parsed = _public('parse_source')(source, handler)
    assert parsed.source is source
    assert parsed.handler is handler
    assert not parsed.tree.root_node.has_error
    declaration = parsed.tree.root_node.named_children[0]
    assert source[declaration.start_byte:declaration.end_byte].decode('utf-8').startswith('class Café:')


# Request: Analyze an existing tree -> avoid any second parse or file access.
def test_analyzer_accepts_caller_owned_tree():
    handler = PythonHandler()
    source = b'class Repo:\n def run(self): pass\n'
    tree = handler.get_parser().parse(source)
    parsed = _public('ParsedSource')(source, tree, handler)
    analyzer = _public('SourceAnalyzer')(handler, extract_structure=True)
    result = analyzer.analyze(parsed, source_name='unsaved.py')
    assert parsed.tree is tree
    assert result.file_name == 'unsaved.py'
    assert result.structure.classes[0].members[0].name == 'run'


# Request: Separate file I/O from analysis -> preserve equivalent extraction.
@pytest.mark.parametrize('structured', [False, True])
def test_file_and_memory_analysis_are_equivalent(tmp_path, structured):
    path = tmp_path / 'source.py'
    source = b'# TODO: inspect\nclass Repo: pass\nclass Client:\n def run(self): return Repo()\n'
    path.write_bytes(source)
    handler = PythonHandler()
    settings = dict(extract_structure=structured, relation=RelationConfigure(enable=True))
    expected = FileProcessor(handler, **settings).process(str(path))
    parsed = _public('parse_source')(source, handler)
    actual = _public('SourceAnalyzer')(handler, **settings).analyze(parsed, source_name=str(path))
    assert asdict(actual) == asdict(expected)


# Request: Preserve extraction state boundaries -> reset searches per source.
def test_analyzer_resets_search_results():
    handler = PythonHandler()
    analyze = _public('SourceAnalyzer')(handler).analyze
    parse = _public('parse_source')
    assert analyze(parse(b'# TODO: first\nclass Repo: pass\n', handler)).comment_tags
    assert analyze(parse(b'class Other: pass\n', handler)).comment_tags == []


# Request: Keep handler/source consistency -> reject a different handler instance.
def test_analyzer_rejects_mismatched_handler():
    handler = PythonHandler()
    parsed = _public('parse_source')(b'class Repo: pass\n', handler)
    with pytest.raises(ValueError, match='handler'):
        _public('SourceAnalyzer')(PythonHandler()).analyze(parsed)


# Request: Select one registered language -> normalize extensions and aliases.
@pytest.mark.parametrize('extension', ['py', '.py', 'PY', ' .PY3 '])
def test_create_handler_normalizes_extension(extension):
    handler = _public('create_handler')(extension)
    assert isinstance(handler, PythonHandler)


# Request: Define unsupported language behavior -> fail explicitly.
@pytest.mark.parametrize('extension', ['', 'unknown', 'module.py', 'python'])
def test_create_handler_rejects_unknown_extension(extension):
    with pytest.raises(ValueError, match='extension'):
        _public('create_handler')(extension)


# Request: Make default construction public -> honor configured visibility.
def test_create_generator_applies_configuration(tmp_path, capsys):
    path = tmp_path / 'source.py'
    path.write_text('class Repo:\n def run(self): pass\n def _hidden(self): pass\n', encoding='utf-8')
    config = _public('GeneratorConfig')(public_only=True, enable_comment=False)
    generator = _public('create_generator')(config)
    output = generator.generate([str(path)])
    assert 'run(' in output
    assert '_hidden(' not in output
    assert config.public_only is True
    assert capsys.readouterr() == ('', '')
    assert list(tmp_path.iterdir()) == [path]


# Request: Reuse the caller's tree -> extraction must not read or parse again.
def test_analysis_uses_no_file_or_parser():
    handler = PythonHandler()
    parsed = tskel.parse_source(b'class Repo: pass\n', handler)
    analyzer = tskel.SourceAnalyzer(handler, extract_structure=True)
    with patch('builtins.open', side_effect=AssertionError('Unexpected file read')), \
            patch.object(handler, 'get_parser', side_effect=AssertionError('Unexpected second parse')):
        result = analyzer.analyze(parsed)
    assert result.structure.classes[0].name == 'Repo'


# Request: Select only the requested handler -> leave other parsers unconstructed.
def test_handler_selection_skips_other_constructors():
    with patch.object(tskel.JavaHandler, '__init__', side_effect=AssertionError('Unexpected Java parser')):
        handler = tskel.create_handler('py')
    assert isinstance(handler, PythonHandler)


# Request: Keep one extension registry -> every declared alias resolves correctly.
def test_handler_aliases_match_registered_metadata():
    from tskel.language_handlers import HANDLER_CLASSES

    for handler_class in HANDLER_CLASSES:
        for extension in handler_class.EXTENSIONS:
            handler = tskel.create_handler(extension)
            assert type(handler) is handler_class
            assert handler.extensions == handler_class.EXTENSIONS
    assert isinstance(tskel.create_handler('h'), tskel.CHandler)
    assert isinstance(tskel.create_handler('tsx'), tskel.TsxHandler)


# Request: Keep configuration owned by callers -> snapshot mutable settings.
def test_generator_does_not_retain_mutable_config_lists(tmp_path):
    path = tmp_path / 'source.py'
    path.write_text('class Repo: pass\n', encoding='utf-8')
    config = tskel.GeneratorConfig(enable_comment=False)
    generator = tskel.create_generator(config)
    config.excludes.append('source')
    config.filters.append('never_match')
    config.comment_scope.clear()
    assert 'Repo' in generator.generate([str(path)])


# Request: Avoid automatic YAML loading -> only explicit loader calls read it.
def test_default_generator_ignores_working_directory_yaml(tmp_path, monkeypatch):
    (tmp_path / 'tskel.yaml').write_text('format: invalid\n', encoding='utf-8')
    path = tmp_path / 'source.py'
    path.write_text('class Repo: pass\n', encoding='utf-8')
    monkeypatch.chdir(tmp_path)
    assert 'Repo' in tskel.create_generator().generate([str(path)])


# Request: Preserve default contracts -> factory comments follow GeneratorConfig.
def test_generator_defaults_keep_comment_policies(tmp_path):
    path = tmp_path / 'source.py'
    path.write_text('class Repo:\n """Stored values."""\n pass\n', encoding='utf-8')
    assert 'Stored values.' in tskel.create_generator().generate([str(path)])
    assert 'Stored values.' not in tskel.ContextGenerator([PythonHandler()]).generate([str(path)])
