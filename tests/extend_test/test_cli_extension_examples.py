"""Run custom commands with unchanged tskel options and installed imports."""

import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / 'examples/extends/extensions'
PROGRAMS = ('forward_cli_options', 'custom_extraction', 'custom_output', 'generate_in_process')


def _run(program, args, cwd):
    env = os.environ.copy()
    env['PYTHONPATH'] = str(ROOT / 'src')
    return subprocess.run([sys.executable, str(EXAMPLES / (program + '.py')), *args],
                          cwd=cwd, env=env, capture_output=True, text=True, encoding='utf-8')


# Request: Provide sample programs -> execute each with ordinary forwarded options.
@pytest.mark.parametrize('program', PROGRAMS)
def test_extension_sample_runs(program, tmp_path):
    assert (EXAMPLES / (program + '.py')).is_file(), f'Extension sample missing: {program}'
    source = tmp_path / 'source.py'
    source.write_text('# TODO: hidden\n# FIXME: kept\nclass Repo:\n def run(self): pass\n', encoding='utf-8')
    result = _run(program, [str(source), '--lang', 'py', '--comment', 'false'], tmp_path)
    assert result.returncode == 0, result.stderr
    if program == 'generate_in_process':
        assert result.stderr == ''
    else:
        assert result.stderr.startswith('Completed generating the code outline.\n\nFormat: ')
        assert 'Completed generating the code outline.' in result.stderr
    assert 'Repo' in result.stdout
    assert ('TODO: hidden' in result.stdout) == (program in ('forward_cli_options', 'custom_output'))
    assert ('# Application context' in result.stdout) == (program in ('custom_output', 'generate_in_process'))
    assert list(tmp_path.iterdir()) == [source]


# Request: Use --file unchanged -> CLI saves transformed content; in-process mode does not.
@pytest.mark.parametrize('program', PROGRAMS)
def test_extension_sample_file_output_behavior(program, tmp_path):
    assert (EXAMPLES / (program + '.py')).is_file(), f'Extension sample missing: {program}'
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    result = _run(program, [str(source), '--file', 'chosen.txt'], tmp_path)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / 'chosen.txt').exists() == (program != 'generate_in_process')
    if program == 'custom_output':
        assert '# Application context' in (tmp_path / 'chosen.txt').read_text(encoding='utf-8')


# Request: Imports must be inert -> sample modules define policies without executing them.
@pytest.mark.parametrize('program', PROGRAMS + ('collect_functions', 'collect_classes', 'print_ast'))
def test_extension_sample_import_is_inert(program, capsys, monkeypatch):
    assert (EXAMPLES / (program + '.py')).is_file(), f'Extension sample missing: {program}'
    monkeypatch.syspath_prepend(str(EXAMPLES))
    module = __import__(program)
    assert callable(module.main)
    assert capsys.readouterr() == ('', '')


# Request: Samples support standard help -> forward it without reading source inputs.
@pytest.mark.detailed
@pytest.mark.parametrize('program', PROGRAMS + ('collect_functions', 'collect_classes', 'print_ast'))
def test_extension_sample_help(program, tmp_path):
    assert (EXAMPLES / (program + '.py')).is_file(), f'Extension sample missing: {program}'
    result = _run(program, ['--help'], tmp_path)
    assert result.returncode == 0, result.stderr
    assert '--output' in result.stdout
    assert result.stderr == ''


# Request: Consistent output naming -> the concrete example accepts the public output keyword.
@pytest.mark.parametrize('format_name', ('text', 'plantuml', 'mermaid'))
def test_output_example_accepts_output_keyword(format_name, monkeypatch):
    from tskel import OutputTransform

    monkeypatch.syspath_prepend(str(EXAMPLES))
    from custom_output import TextHeaderTransform

    transform = TextHeaderTransform()
    assert isinstance(transform, OutputTransform)
    actual = transform.transform(output='body', output_format=format_name)
    assert actual == ('# Application context\n\nbody' if format_name == 'text' else 'body')


# Request: Example policies retain other tags -> identify the tag, not message words.
@pytest.mark.parametrize('disable_lines', [False, True])
def test_extraction_sample_filters_tag_names(tmp_path, disable_lines):
    source = tmp_path / 'source.py'
    source.write_text('# Todo: remove\n# FIXME: TODO still pending\nclass Repo:\n def run(self): pass\n', encoding='utf-8')
    config = tmp_path / 'settings.yaml'
    config.write_text('comment: {enable: false}\ncomment_tag: {disable_lines: ' +
                      str(disable_lines).lower() + '}\n', encoding='utf-8')
    result = _run('custom_extraction', [str(source), '--config', str(config)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert 'Todo: remove' not in result.stdout
    assert 'FIXME: TODO still pending' in result.stdout


# Request: Handle AST results through an extension -> expose typed function values to callers.
def test_function_collector_retains_detached_values(monkeypatch):
    from dataclasses import asdict

    from tskel import SourceAnalyzer, create_handler, parse_source
    from tskel.models import MemberDeclaration

    assert (EXAMPLES / 'collect_functions.py').is_file(), 'AST collection sample missing'
    monkeypatch.syspath_prepend(str(EXAMPLES))
    from collect_functions import FunctionCollector

    handler = create_handler('py')
    source = 'def café(value: int = 1) -> str:\n    return str(value)\n'.encode('utf-8')
    parsed = parse_source(source, handler)
    expected = SourceAnalyzer(handler).analyze(parsed)
    assert FunctionCollector().transform(parsed, expected) is expected
    collector = FunctionCollector()
    analyzer = SourceAnalyzer(handler, extraction_transform=collector)
    actual = analyzer.analyze(parsed)
    assert asdict(actual) == asdict(expected)
    assert parsed.tree.root_node.text == source
    assert len(collector.functions) == 1
    function = collector.functions[0]
    assert isinstance(function, MemberDeclaration)
    assert function.name == 'café'
    assert function.type_name == 'str'
    parameter = function.parameter_declarations[0]
    assert (parameter.name, parameter.type_name, parameter.default_value) == ('value', 'int', '1')

    analyzer.analyze(parse_source(b'def second(): pass\n', handler))
    assert [function.name for function in collector.functions] == ['café', 'second']
    assert FunctionCollector().functions == []


# Request: Use supplied ASTs -> collection follows each handler and retains raw private nodes.
@pytest.mark.parametrize(('language', 'source', 'names'), (
    ('py', b'class Repo:\n def _hidden(self):\n  def nested(): pass\n  return nested()\n',
     ['_hidden', 'nested']),
    ('js', b'class Repo { run(value = 1) { return value; } }', ['run']),
    ('py', b'class Empty: pass\n', []),
))
def test_function_collector_uses_native_language_nodes(language, source, names, monkeypatch):
    from tskel import SourceAnalyzer, create_handler, parse_source

    assert (EXAMPLES / 'collect_functions.py').is_file(), 'AST collection sample missing'
    monkeypatch.syspath_prepend(str(EXAMPLES))
    from collect_functions import FunctionCollector

    handler = create_handler(language)
    parsed = parse_source(source, handler)
    assert not parsed.tree.root_node.has_error
    collector = FunctionCollector()
    SourceAnalyzer(handler, public_only=True, extraction_transform=collector).analyze(parsed)
    assert [function.name for function in collector.functions] == names


# Request: Easy AST use from a custom program -> ordinary options return custom values without saving.
@pytest.mark.parametrize('format_name', ('text', 'mermaid'))
def test_function_collection_program_uses_cli_options(tmp_path, format_name):
    assert (EXAMPLES / 'collect_functions.py').is_file(), 'AST collection sample missing'
    source = tmp_path / 'source.py'
    source.write_text('def greet(value: int = 1) -> str:\n    return str(value)\n', encoding='utf-8')
    completed = _run('collect_functions', [str(source), '--lang', 'py', '--format', format_name,
                                          '--file', 'not-written.txt'], tmp_path)
    assert completed.returncode == 0, completed.stderr
    assert completed.stderr == ''
    assert 'Function: greet -> str' in completed.stdout
    assert 'Parameter: value int 1' in completed.stdout
    assert 'Processed files: 1' in completed.stdout
    assert list(tmp_path.iterdir()) == [source]


# Request: Print the parsed AST directly -> emit the original native node representation.
def test_ast_printer_returns_original_extraction(monkeypatch, capsys):
    from tskel import SourceAnalyzer, create_handler, parse_source

    assert (EXAMPLES / 'print_ast.py').is_file(), 'Native AST output sample missing'
    monkeypatch.syspath_prepend(str(EXAMPLES))
    from print_ast import AstPrinter

    source = 'class Café: pass\n'.encode('utf-8')
    parsed = parse_source(source, create_handler('py'))
    result = SourceAnalyzer(parsed.handler).analyze(parsed)
    assert AstPrinter().transform(parsed, result) is result
    assert capsys.readouterr() == (str(parsed.tree.root_node) + '\n', '')
    assert parsed.tree.root_node.text == source


# Request: Use extensions to print native ASTs -> command output matches the selected parser.
@pytest.mark.parametrize(('language', 'source'), (
    ('py', b'def greet(value: int = 1) -> str:\n return str(value)\n'),
    ('js', b'class Repo { run(value) { return value; } }'),
    ('py', b''),
))
def test_ast_output_program_prints_native_tree(language, source, tmp_path):
    from tskel import create_handler, parse_source

    assert (EXAMPLES / 'print_ast.py').is_file(), 'Native AST output sample missing'
    path = tmp_path / ('source.' + language)
    path.write_bytes(source)
    expected = str(parse_source(source, create_handler(language)).tree.root_node)
    completed = _run('print_ast', [str(path), '--lang', language, '--file', 'not-written.txt'], tmp_path)
    assert completed.returncode == 0, completed.stderr
    assert completed.stderr == ''
    assert completed.stdout == expected + '\n'
    assert list(tmp_path.iterdir()) == [path]


# Request: Implement collect_classes.py -> expose detached inheritance and member values.
def test_class_collector_retains_class_metadata(monkeypatch):
    from dataclasses import asdict

    from tskel import SourceAnalyzer, create_handler, parse_source
    from tskel.models import ClassDeclaration

    assert (EXAMPLES / 'collect_classes.py').is_file(), 'Class collection sample missing'
    monkeypatch.syspath_prepend(str(EXAMPLES))
    from collect_classes import ClassCollector

    source = ('class Outer(Base):\n count: int = 1\n'
              ' def _hidden(self, value: int = 2) -> str: return str(value)\n'
              ' class Café: pass\n').encode('utf-8')
    handler = create_handler('py')
    parsed = parse_source(source, handler)
    expected = SourceAnalyzer(handler, public_only=True).analyze(parsed)
    assert ClassCollector().transform(parsed, expected) is expected
    collector = ClassCollector()
    analyzer = SourceAnalyzer(handler, public_only=True, extraction_transform=collector)
    assert asdict(analyzer.analyze(parsed)) == asdict(expected)
    assert parsed.tree.root_node.text == source
    assert [item.qualified_name for item in collector.classes] == ['Outer', 'Outer.Café']
    outer, nested = collector.classes
    assert isinstance(outer, ClassDeclaration)
    assert outer.bases == ('Base',)
    assert source[nested.start_byte:nested.end_byte].decode('utf-8') == 'class Café: pass'
    members = {member.name: member for member in outer.members}
    assert members['count'].is_attribute
    assert members['count'].type_name == 'int'
    assert members['_hidden'].type_name == 'str'
    parameter = members['_hidden'].parameter_declarations[0]
    assert (parameter.name, parameter.type_name, parameter.default_value) == ('value', 'int', '2')

    analyzer.analyze(parse_source(b'class Second: pass\n', handler))
    assert [item.name for item in collector.classes] == ['Outer', 'Café', 'Second']
    assert ClassCollector().classes == []


# Request: Collect classes through extensions -> use native handlers and exclude other containers.
@pytest.mark.parametrize(('language', 'source', 'names'), (
    ('js', b'class Repo extends Base { run(value) { return value; } }', ['Repo']),
    ('java', b'interface Contract {} class Repo extends Base implements Contract {}', ['Repo']),
    ('py', b'def standalone(): pass\n', []),
))
def test_class_collector_selects_class_declarations(language, source, names, monkeypatch):
    from tskel import SourceAnalyzer, create_handler, parse_source

    assert (EXAMPLES / 'collect_classes.py').is_file(), 'Class collection sample missing'
    monkeypatch.syspath_prepend(str(EXAMPLES))
    from collect_classes import ClassCollector

    handler = create_handler(language)
    parsed = parse_source(source, handler)
    assert not parsed.tree.root_node.has_error
    collector = ClassCollector()
    SourceAnalyzer(handler, extraction_transform=collector).analyze(parsed)
    assert [item.name for item in collector.classes] == names
    if names:
        assert 'Base' in collector.classes[0].bases


# Request: Implement a runnable class collector -> reuse options without saving generated files.
@pytest.mark.parametrize('format_name', ('text', 'mermaid'))
def test_class_collection_program_uses_cli_options(tmp_path, format_name):
    assert (EXAMPLES / 'collect_classes.py').is_file(), 'Class collection sample missing'
    source = tmp_path / 'source.py'
    source.write_text('class Repo(Base):\n def _hidden(self) -> str: return "value"\n', encoding='utf-8')
    completed = _run('collect_classes', [str(source), '--lang', 'py', '--format', format_name,
                                        '--public-only', '--file', 'not-written.txt'], tmp_path)
    assert completed.returncode == 0, completed.stderr
    assert completed.stderr == ''
    assert 'Class: Repo' in completed.stdout
    assert 'Bases: Base' in completed.stdout
    assert 'Member: _hidden str' in completed.stdout
    assert 'Processed files: 1' in completed.stdout
    assert list(tmp_path.iterdir()) == [source]
