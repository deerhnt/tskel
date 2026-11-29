"""Verify that summaries identify source inputs without a second root field."""

from pathlib import Path

import pytest

from tskel import cli, generate_from_args


# Request: "Source path only" -> show the input path without another root field.
@pytest.mark.parametrize('format_name', ['text', 'mermaid', 'plantuml'])
@pytest.mark.parametrize('mode', ['display', 'file', 'segment', 'quiet'])
def test_summary_identifies_source_input(tmp_path: Path, monkeypatch, capsys, format_name: str, mode: str):
    monkeypatch.chdir(tmp_path)
    source_dir = tmp_path / 'examples'
    source_dir.mkdir()
    (source_dir / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')
    args = ['examples', '--format', format_name]
    if mode in ['file', 'segment']:
        args += ['--file', 'context.txt']
    if mode == 'segment':
        args.append('--segment=1')
    if mode == 'quiet':
        args.append('--quiet')

    cli.main(args)

    output = capsys.readouterr()
    if mode == 'quiet':
        assert output.err == ''
    else:
        assert output.err.startswith('Completed generating the code outline.\n\nFormat: ')
        assert output.err.endswith('Source path: examples/\n\n')
    assert 'Base path' not in output.err
    assert 'Base path' not in output.out
    if mode in ['file', 'segment']:
        assert 'Base path' not in (tmp_path / 'context.txt').read_text(encoding='utf-8')
    if mode == 'segment':
        for partition in (tmp_path / '.tskel').iterdir():
            assert 'Base path' not in partition.read_text(encoding='utf-8')


# Request: Consider multiple source inputs -> preserve unambiguous document paths.
def test_generation_resolves_multiple_source_paths(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ['first', 'second']:
        directory = tmp_path / name
        directory.mkdir()
        (directory / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')

    result = generate_from_args(['first', 'second'])

    assert '## first/source.py' in result.document
    assert '## second/source.py' in result.document
    assert 'Base path' not in result.document


# Request: Consider multiple inputs -> list mixed source paths in caller order.
@pytest.mark.parametrize('file', [False, True])
def test_summary_lists_multiple_source_inputs(tmp_path: Path, monkeypatch, capsys, file: bool):
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / 'second dir'
    directory.mkdir()
    (directory / 'second.py').write_text('class Second: pass\n', encoding='utf-8')
    (tmp_path / 'first.py').write_text('class First: pass\n', encoding='utf-8')
    args = [str(directory), 'first.py']
    if file:
        args += ['--file', 'context.txt']

    cli.main(args)

    output = capsys.readouterr()
    assert output.err.endswith('Source paths:\n  - second dir/\n  - first.py\n\n')
    assert 'Base path' not in output.err
    assert 'Source path' not in output.out
    document = (tmp_path / 'context.txt').read_text(encoding='utf-8') if file else output.out
    assert '## second dir/second.py' in document
    assert '## first.py' in document
