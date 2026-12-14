"""Protect the schema and output boundaries independently of CLI execution."""

import argparse
import importlib
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock, call, patch

import pytest

from tskel.configuration import GeneratorConfig
from tskel.output.report import CliReportFormatter, FileWriter
from tskel import GenerationResult, PartitionDocument


def test_boolean_options_do_not_require_setuptools():
    source = Path(__file__).resolve().parents[1] / 'src'
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(source)!r})\n"
        "sys.modules['setuptools'] = None\n"
        "from tskel.arguments import build_arg_parser\n"
        "args = build_arg_parser().parse_args(['--comment=false', '--gitignore=true'])\n"
        "assert args.enable_comment is False\n"
        "assert args.gitignore is True\n"
    )
    result = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_argument_builder_preserves_help_and_creates_independent_parsers():
    from tskel.arguments import ArgumentParserBuilder, build_arg_parser

    builder = ArgumentParserBuilder()
    parser = builder.build()
    parser.add_argument('--local-option')
    other = builder.build()
    assert '--local-option' not in other.format_help()
    assert other.format_help() == build_arg_parser().format_help()
    options = other.parse_args(['src', '--file', 'true', '--comment', 'false', '--lang', 'py'])
    assert options.paths == ['src']
    assert options.file == 'true'
    assert options.enable_comment == 0
    assert options.lang == 'py'


def test_argument_builder_keeps_library_help_and_error_boundary(capsys):
    from tskel.arguments import ArgumentParserBuilder, CliHelpRequested, _LibraryArgumentParser

    parser = ArgumentParserBuilder().build(_LibraryArgumentParser)
    with pytest.raises(CliHelpRequested):
        parser.parse_args(['--help'])
    with pytest.raises(argparse.ArgumentError):
        parser.parse_args(['--unknown'])
    assert capsys.readouterr() == ('', '')


def test_help_identifies_default_file_option_forms():
    from tskel.arguments import build_arg_parser

    help_text = ' '.join(build_arg_parser().format_help().split())
    assert '--output 1' in help_text
    assert 'the value true also selects it' in help_text
    assert 'Other values are filenames.' in help_text


def test_primary_cli_aliases_match_long_options():
    from tskel.arguments import build_arg_parser

    parser = build_arg_parser()
    short = parser.parse_args(['-o', 'out.json', '-f', 'json', '-d', '2', '-s', '1', '-l', 'py',
                               '-S', 'python', '-P', '-C', '0', '-g', '0', '-c', 'cfg.yml',
                               '-i', '*.py', '-x', 'test_', '-m', 'MyClass', '-q', 'src'])
    long = parser.parse_args(['--output', 'out.json', '--format', 'json', '--detail', '2', '--segment', '1',
                              '--lang', 'py', '--style', 'python', '--public-only', '--comment', '0',
                              '--gitignore', '0', '--config', 'cfg.yml', '--include', '*.py',
                              '--exclude', 'test_', '--match', 'MyClass', '--quiet', 'src'])
    assert vars(short) == vars(long)


def test_legacy_options_parse_but_are_hidden():
    from tskel.arguments import build_arg_parser

    parser = build_arg_parser()
    legacy = ['--file', '--json_level', '--json-level', '--public_only', '--comment_scope',
              '--glob', '--filter', '--regexp', '-e']
    options = parser.parse_args(['--file', '--json_level=2', '--json-level=3', '--public_only',
                                 '--comment_scope=class', '--glob=*.py', '--filter=UserService',
                                 '--regexp=^get_', '-e', '^set_'])
    assert (options.file, options.json_level, options.public_only) == ('', 3, True)
    assert (options.comment_scope, options.globs) == (['class'], ['*.py'])
    assert len(options.content_filters) == 1
    assert len(options.content_regexps) == 2
    help_options = parser.format_help().split()
    assert all(flag not in help_options and f'{flag},' not in help_options for flag in legacy)


@pytest.mark.parametrize('value, expected', [('-j', 'json=compact'), ('-j=compact', 'json=compact'),
                                             ('-j=pretty', 'json')])
def test_short_json_preserves_positional_path(value, expected):
    from tskel.arguments import build_arg_parser

    options = build_arg_parser().parse_args([value, 'src'])
    assert options.format == expected
    assert options.paths == ['src']


def test_match_accepts_literal_and_regex_queries():
    from tskel.arguments import build_arg_parser

    options = build_arg_parser().parse_args(['-m', 'UserService', '--match=/^get_.*/i'])
    literal, regex = options.content_filters
    assert literal.expression is None
    assert literal.matches('class UserService')
    assert regex.expression is not None
    assert regex.matches('GET_value')
    assert not regex.matches('prefix_GET_value')


@pytest.mark.parametrize('arguments', [['-o', '--', 'src'], ['src', '-o']])
def test_bare_output_can_select_default_without_consuming_path(arguments):
    from tskel.arguments import build_arg_parser

    options = build_arg_parser().parse_args(arguments)
    assert options.file == ''
    assert options.paths == ['src']


@pytest.mark.parametrize('file,segment', [(None, 0), ('context.txt', 0), ('context.txt', 1)])
def test_cli_output_keeps_status_and_output_in_order(file, segment, tmp_path, monkeypatch):
    from tskel.output.cli_output import CliOutput

    monkeypatch.chdir(tmp_path)
    report = Mock(spec=CliReportFormatter)
    report.build_status.return_value = 'status'
    report.build_write_summary.return_value = 'write summary'
    writer = Mock(spec=FileWriter)
    config = GeneratorConfig(paths=['src'], file=file, segment=segment)
    partition = PartitionDocument('part.txt', 'partition', [])
    result = GenerationResult('context', 'report', 1, [], 7, [partition])
    with patch('builtins.print') as emit:
        CliOutput(report, writer).emit(config, result)
    assert emit.call_args_list == [
        call('status', file=sys.stderr, end='\n\n', flush=True),
        call('context' if file is None else 'write summary', end='\n\n', flush=True),
    ]
    report.build_status.assert_called_once_with(
        ['src'], 'report',
        output_format='text', style='auto',
    )
    if file is None:
        report.build_write_summary.assert_not_called()
        writer.write.assert_not_called()
        writer.write_files.assert_not_called()
    elif segment:
        report.build_write_summary.assert_called_once_with(str(tmp_path / file), 2, str(tmp_path / '.tskel'))
        writer.write_files.assert_called_once_with([
            (str(tmp_path / file), 'context'),
            (str(tmp_path / '.tskel' / 'part.txt'), 'partition'),
        ])
        writer.write.assert_not_called()
    else:
        report.build_write_summary.assert_called_once_with(str(tmp_path / file), 1, None)
        writer.write.assert_called_once_with('context', str(tmp_path / file))
        writer.write_files.assert_not_called()


def test_cli_output_preflights_all_files_before_writes(tmp_path, monkeypatch, capsys):
    from tskel.output.cli_output import CliOutput

    monkeypatch.chdir(tmp_path)
    config = GeneratorConfig(file='context.txt', segment=1)
    result = GenerationResult('context', '', 1, [], 7, [
        PartitionDocument('same.txt', 'first', []),
        PartitionDocument('same.txt', 'second', []),
    ])
    with pytest.raises(ValueError, match='colliding'):
        CliOutput(CliReportFormatter(), FileWriter()).emit(config, result)
    assert list(tmp_path.iterdir()) == []
    assert capsys.readouterr() == ('', '')


def test_cli_output_formats_paths_without_a_relative_path(tmp_path, monkeypatch, capsys):
    from tskel.output.cli_output import CliOutput

    output_dir = tmp_path / 'output'
    output_dir.mkdir()
    source = tmp_path / 'src' / 'source.py'
    destination = output_dir / 'context.txt'
    monkeypatch.chdir(tmp_path)
    original_relpath = os.path.relpath

    def relpath(path: str, start: str) -> str:
        if path in (str(source), str(output_dir)):
            raise ValueError('path and start are on different drives')
        return original_relpath(path, start)

    monkeypatch.setattr(os.path, 'relpath', relpath)
    config = GeneratorConfig(paths=[str(source)], file=str(destination))
    generation = GenerationResult('context', 'report', 1, [], 7)
    CliOutput(CliReportFormatter(), FileWriter()).emit(config, generation)

    stdout, stderr = capsys.readouterr()
    assert destination.read_text(encoding='utf-8') == 'context'
    assert f'Output directory: {output_dir.as_posix()}/' in stdout
    assert f'Source path: {source.as_posix()}' in stderr


def test_result_records_live_below_their_stage():
    from tskel import ExtractionResult

    assert ExtractionResult is importlib.import_module('tskel.extraction.result').ExtractionResult
    assert GenerationResult is importlib.import_module('tskel.output.generation_result').GenerationResult
    assert PartitionDocument is importlib.import_module('tskel.output.generation_result').PartitionDocument
