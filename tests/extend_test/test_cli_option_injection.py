"""Verify shared CLI options and extension boundaries with real parsing."""

import argparse
from dataclasses import replace
import inspect
import json

import pytest

import tskel
from tskel import cli


def _public(name):
    assert hasattr(tskel, name), f'Public extension API missing: {name}'
    return getattr(tskel, name)


def _source(directory):
    """Write a real source fixture containing a searchable tag and a class."""
    path = directory / 'source.py'
    path.write_text('# TODO: hidden\n# FIXME: kept\nclass Repo:\n def run(self): pass\n', encoding='utf-8')
    return path


def _extraction_transform():
    class DropTodo(_public('ExtractionTransform')):
        """Record native tree access while filtering standard tag results."""

        def __init__(self):
            self.sources = []

        def __bool__(self):
            return False

        def transform(self, parsed, result):
            self.sources.append(parsed)
            assert not parsed.tree.root_node.has_error
            return replace(result, comment_tags=[tag for tag in result.comment_tags if 'TODO' not in tag])

    return DropTodo()


def _output_transform():
    class MarkOutput(_public('OutputTransform')):
        """Record every completed document before adding a format-valid marker."""

        def __init__(self):
            self.calls = []

        def __bool__(self):
            return False

        def transform(self, output, output_format):
            self.calls.append((output, output_format))
            if output_format == 'json':
                data = json.loads(output)
                data['extension_marker'] = 'EXTENSION MARKER'
                return json.dumps(data, ensure_ascii=False)
            prefix = {'text': '#', 'plantuml': "'", 'mermaid': '%%'}[output_format]
            return output + '\n' + prefix + ' EXTENSION MARKER'

    return MarkOutput()


# Request: Reuse CLI options directly -> preserve settings, YAML, and argument lists.
def test_parse_configuration_reuses_cli_rules(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text('excludes: [vendor]\nfilters: [first]\ncomment: {enable: true}\n', encoding='utf-8')
    args = ['src', '--lang', 'py', '--public-only', '--comment', 'false',
            '--exclude', 'generated', '--filter', 'second', '--style', 'simple']
    original = args.copy()
    config = _public('parse_configuration')(args)
    assert config.paths == ['src']
    assert config.lang == 'py'
    assert config.public_only is True
    assert not config.enable_comment
    assert config.excludes == ['vendor', 'generated']
    assert config.filters == ['first', 'second']
    assert config.style == 'simple'
    assert args == original


# Request: Preserve --file option semantics -> bare, 1, and true choose format defaults.
@pytest.mark.parametrize('file_args', [['--file'], ['--file', '1'], ['--file', 'true']])
@pytest.mark.parametrize(('format_name', 'suffix'), [('text', 'txt'), ('plantuml', 'puml'), ('mermaid', 'mmd'), ('json', 'json')])
def test_argument_api_resolves_file_defaults(tmp_path, monkeypatch, file_args, format_name, suffix):
    monkeypatch.chdir(tmp_path)
    config = _public('parse_configuration')(['src', '--format', format_name, *file_args])
    assert config.file == '.tskel.' + suffix


# Request: Library calls must not exit -> syntax errors remain exceptions without output.
@pytest.mark.parametrize('args', [['--unknown'], ['--format', 'unknown'], ['--segment', '6'],
                                 ['--comment', 'invalid'], ['--gitignore', 'invalid'], ['--config']])
def test_argument_errors_are_silent(args, capsys):
    parse = _public('parse_configuration')
    with pytest.raises(argparse.ArgumentError):
        parse(args)
    assert capsys.readouterr() == ('', '')


# Request: Share help without process exit -> return help through the documented exception.
@pytest.mark.parametrize('flag', ['--help', '-h'])
def test_library_help_is_silent(flag, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text('invalid: true\n', encoding='utf-8')
    for function in ('parse_configuration', 'generate_from_args'):
        with pytest.raises(_public('CliHelpRequested')) as error:
            _public(function)([flag])
        assert '--file' in error.value.help_text
    assert capsys.readouterr() == ('', '')


# Request: Make injection easy -> compose both transforms with ordinary options.
@pytest.mark.parametrize('format_name', ['text', 'json'])
def test_generate_from_args_applies_both_transforms(tmp_path, monkeypatch, capsys, format_name):
    monkeypatch.chdir(tmp_path)
    path = _source(tmp_path)
    extraction, output_transform = _extraction_transform(), _output_transform()
    result = _public('generate_from_args')([str(path), '--lang', 'py', '--comment', 'false', '--format', format_name],
                                         extraction_transform=extraction, output_transform=output_transform)
    assert result.document.count('EXTENSION MARKER') == 1
    assert result.processed_file_count == 1
    assert result.total_size_bytes == path.stat().st_size
    assert result.class_names == ['Repo']
    assert len(extraction.sources) == len(output_transform.calls) == 1
    assert output_transform.calls[0][1] == format_name
    if format_name == 'json':
        file, = json.loads(result.document)['files']
        assert file['class_names'] == ['Repo']
        assert file['comment_tags'] == [{'tag': 'FIXME', 'text': 'kept', 'line': 2}]
    else:
        assert 'TODO: hidden' not in result.document
        assert 'FIXME: kept' in result.document
    assert 'EXTENSION MARKER' not in result.report
    assert capsys.readouterr() == ('', '')


# Request: Return-only generation -> --file prepares partitions without saving them.
@pytest.mark.parametrize('format_name', ['text', 'plantuml', 'mermaid'])
def test_argument_generation_does_not_write(tmp_path, monkeypatch, capsys, format_name):
    monkeypatch.chdir(tmp_path)
    path = _source(tmp_path)
    transform = _output_transform()
    result = _public('generate_from_args')([str(path), '--file', 'index.txt', '--segment', '1',
                                          '--format', format_name], output_transform=transform)
    assert len(result.partitions) == 1
    assert len(transform.calls) == 2
    assert result.document.count('EXTENSION MARKER') == 1
    assert result.partitions[0].document.count('EXTENSION MARKER') == 1
    assert '.tskel/_root.' in result.document
    assert list(tmp_path.iterdir()) == [path]
    assert capsys.readouterr() == ('', '')


# Request: YAML-only segmentation does not automatically enable file output.
def test_argument_generation_keeps_yaml_display_segmentation_rule(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = _source(tmp_path)
    (tmp_path / 'tskel.yaml').write_text('segment: 1\nfile: false\n', encoding='utf-8')
    result = _public('generate_from_args')([str(path)])
    assert result.partitions == []


# Request: Native tree reuse -> direct analysis invokes the extension without reparsing.
def test_direct_analysis_uses_extraction_extension():
    extension = _extraction_transform()
    handler = tskel.PythonHandler()
    parsed = tskel.parse_source(b'# TODO: hidden\nclass Repo: pass\n', handler)
    analyzer = tskel.SourceAnalyzer(handler, extraction_transform=extension)
    result = analyzer.analyze(parsed)
    assert result.comment_tags == []
    assert extension.sources == [parsed]


# Request: One output transform per output -> cover direct generation and empty input.
@pytest.mark.parametrize('format_name', ['text', 'plantuml', 'mermaid'])
@pytest.mark.parametrize('empty', [False, True])
def test_direct_generation_applies_output_transform_once(tmp_path, format_name, empty):
    extension = _output_transform()
    if not empty:
        _source(tmp_path)
    config = tskel.GeneratorConfig(format=format_name)
    generator = tskel.create_generator(config, output_transform=extension)
    output = generator.generate([str(tmp_path)])
    assert output.count('EXTENSION MARKER') == 1
    assert len(extension.calls) == 1


# Request: Forward CLI arguments unchanged -> use the public entry with an explicit list.
def test_cli_main_accepts_output_transform(tmp_path, monkeypatch, capsys):
    assert 'argv' in inspect.signature(cli.main).parameters, 'CLI must accept forwarded arguments'
    monkeypatch.chdir(tmp_path)
    path = _source(tmp_path)
    extension = _output_transform()
    cli.main([str(path), '--file', 'chosen.txt'], output_transform=extension)
    assert 'EXTENSION MARKER' in (tmp_path / 'chosen.txt').read_text(encoding='utf-8')
    assert 'EXTENSION MARKER' not in capsys.readouterr().out


# Request: Keep process-argument forwarding -> omitted argv uses sys.argv.
def test_cli_main_uses_process_arguments(tmp_path, monkeypatch, capsys):
    assert 'argv' in inspect.signature(cli.main).parameters, 'CLI must accept forwarded arguments'
    monkeypatch.chdir(tmp_path)
    path = _source(tmp_path)
    monkeypatch.setattr('sys.argv', ['custom-program', str(path), '--lang', 'py'])
    cli.main()
    assert 'Repo' in capsys.readouterr().out


# Request: Preserve CLI errors and help -> expected exit/output behavior is unchanged.
def test_cli_main_handles_argument_errors_and_help(capsys):
    assert 'argv' in inspect.signature(cli.main).parameters, 'CLI must accept forwarded arguments'
    with pytest.raises(SystemExit) as error:
        cli.main(['--unknown-option'])
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert 'usage: tskel' in captured.err
    cli.main(['--help'])
    captured = capsys.readouterr()
    assert '--file' in captured.out
    assert captured.err == ''


# Request: Simple abstract contracts -> each extension requires exactly one method.
def test_extension_contracts_are_abstract():
    for name in ('ExtractionTransform', 'OutputTransform'):
        contract = _public(name)
        assert inspect.isabstract(contract)
        assert contract.__abstractmethods__ == frozenset({'transform'})
        with pytest.raises(TypeError):
            contract()


# Request: Preserve all option mappings -> honor repeated scopes and filtering controls.
def test_argument_api_maps_remaining_options(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = tskel.parse_configuration([
        'one', 'two', '--public_only', '--gitignore', 'false',
        '--comment_scope', 'class', '--comment_scope', 'method',
        '--exclude', 'first', '--exclude', 'second', '--segment', '2',
    ])
    assert config.paths == ['one', 'two']
    assert config.public_only is True
    assert config.disable_gitignore is True
    assert config.comment_scope == {tskel.CommentType.CLASS, tskel.CommentType.METHOD}
    assert config.excludes == ['first', 'second']
    assert config.segment == 2


# Request: Preserve configuration failures -> invalid YAML is distinct from argument errors.
def test_argument_api_preserves_configuration_errors(tmp_path, monkeypatch, capsys):
    from tskel.configuration import ConfigurationError

    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text('format: unknown\n', encoding='utf-8')
    with pytest.raises(ConfigurationError):
        tskel.parse_configuration([])
    assert capsys.readouterr() == ('', '')
    with pytest.raises(SystemExit) as error:
        cli.main([])
    assert error.value.code == 1
    assert capsys.readouterr().err.startswith('Error: ')


# Request: Preserve native object boundaries -> no extra parser call inside an extension.
def test_transformed_analysis_reuses_native_tree():
    from unittest.mock import patch

    extension = _extraction_transform()
    handler = tskel.PythonHandler()
    parsed = tskel.parse_source(b'# TODO: hidden\nclass Repo: pass\n', handler)
    analyzer = tskel.SourceAnalyzer(handler, extraction_transform=extension)
    with patch.object(handler, 'get_parser', side_effect=AssertionError('Unexpected reparse')), \
            patch('builtins.open', side_effect=AssertionError('Unexpected read')):
        result = analyzer.analyze(parsed)
    assert result.comment_tags == []
    assert extension.sources[0].tree is parsed.tree


# Request: Reuse supplied instances -> file aliases share policy without duplicate calls.
def test_extraction_transform_runs_once_per_file(tmp_path):
    first = _source(tmp_path)
    second = tmp_path / 'other.py3'
    second.write_text('class Other: pass\n', encoding='utf-8')
    extension = _extraction_transform()
    generator = tskel.create_generator(extraction_transform=extension)
    result = generator.generate_with_report([str(tmp_path), str(first)])
    assert len(extension.sources) == result.processed_file_count == 2
    assert result.class_names == ['Other', 'Repo']
    generator.generate([str(first)])
    assert len(extension.sources) == 3


# Request: Honor disabled stages -> transforms receive the standard enabled-stage result.
def test_transform_preserves_disabled_tags(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = _source(tmp_path)
    (tmp_path / 'tskel.yaml').write_text('comment_tag: {enable: false}\ncomment: {enable: false}\n', encoding='utf-8')
    extension = _extraction_transform()
    result = tskel.generate_from_args([str(path)], extraction_transform=extension)
    assert 'TODO: hidden' not in result.document
    assert 'FIXME: kept' not in result.document
    assert len(extension.sources) == 1


# Request: Failures must not silently fall back -> propagate each extension's error.
@pytest.mark.parametrize('stage', ['extraction', 'output'])
def test_transform_errors_propagate(tmp_path, stage):
    path = _source(tmp_path)
    base = tskel.ExtractionTransform if stage == 'extraction' else tskel.OutputTransform

    class Fail(base):
        """Fail deliberately to verify that standard output is not substituted."""

        def transform(self, first, second):
            raise RuntimeError('extension failed')

    with pytest.raises(RuntimeError, match='extension failed'):
        tskel.create_generator(**{stage + '_transform': Fail()}).generate([str(path)])


# Request: Do not reapply extraction policy -> downstream report/graph use transformed values.
@pytest.mark.parametrize('format_name', ['text', 'plantuml', 'mermaid'])
def test_graph_and_report_consume_transformed_extraction(tmp_path, format_name):
    path = _source(tmp_path)

    class RemoveDeclarations(tskel.ExtractionTransform):
        """Remove every declaration representation as one consistent policy."""

        def transform(self, parsed, result):
            return replace(result, structure_lines=[], structure_spans=[], class_names=[],
                           relation_facts=[], structure=tskel.FileStructure())

    result = tskel.create_generator(tskel.GeneratorConfig(format=format_name),
                                    extraction_transform=RemoveDeclarations()).generate_with_report([str(path)])
    assert result.class_names == []
    assert 'Repo' not in result.document
    assert result.processed_file_count == 1


# Request: Exactly-once transformation -> preserve report and partition metadata.
@pytest.mark.parametrize('format_name', ['text', 'plantuml', 'mermaid'])
def test_partition_output_transforms_preserve_metadata(tmp_path, format_name):
    _source(tmp_path)
    config = tskel.GeneratorConfig(format=format_name)
    expected = tskel.create_generator(config).generate_with_report([str(tmp_path)], segment=1)
    transform = _output_transform()
    actual = tskel.create_generator(config, output_transform=transform).generate_with_report([str(tmp_path)], segment=1)
    assert actual.report == expected.report
    assert actual.class_names == expected.class_names
    assert actual.total_size_bytes == expected.total_size_bytes
    assert len(transform.calls) == 1 + len(actual.partitions)
    assert transform.calls[0] == (expected.document, format_name)
    for new, old in zip(actual.partitions, expected.partitions):
        assert new.relative_path == old.relative_path
        assert new.class_names == old.class_names


# Request: Empty output is still the extension result -> do not fall back on truthiness.
def test_empty_output_transform_result_is_honored(tmp_path):
    _source(tmp_path)

    class Empty(tskel.OutputTransform):
        def transform(self, output, output_format):
            return ''

    assert tskel.create_generator(output_transform=Empty()).generate([str(tmp_path)]) == ''
