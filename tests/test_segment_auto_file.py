"""Verify explicit CLI segmentation selects file output when needed."""

from pathlib import Path

import pytest

from tskel import cli, generate_from_args, parse_configuration


@pytest.mark.parametrize('args', [['--segment'], ['--segment', '1'], ['--segment=1'], ['--segment', '0']])
def test_segment_selects_default_file(tmp_path: Path, monkeypatch, capsys, args: list[str]):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'sample.py').write_text('class Repo: pass\n', encoding='utf-8')

    cli.main(['sample.py', *args])

    output = capsys.readouterr()
    assert output.err.startswith('Automatically enabled --file .tskel.txt because --segment was specified.\n\n')
    assert 'Completed generating the code outline.' in output.err
    assert 'Output file: .tskel.txt' in output.out
    assert 'Automatically' not in output.out
    document = (tmp_path / '.tskel.txt').read_text(encoding='utf-8')
    if args[-1] == '0':
        assert 'class Repo:' in document
        assert not (tmp_path / '.tskel').exists()
    else:
        assert '[_root.txt](.tskel/_root.txt)' in document
        assert 'class Repo:' in (tmp_path / '.tskel/_root.txt').read_text(encoding='utf-8')


@pytest.mark.parametrize('quiet', [False, True])
def test_segment_overrides_yaml_display(tmp_path: Path, monkeypatch, capsys, quiet: bool):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text('file: false\n', encoding='utf-8')
    (tmp_path / 'sample.py').write_text('class Repo: pass\n', encoding='utf-8')
    args = ['sample.py', '--segment']
    if quiet:
        args.append('--quiet')

    cli.main(args)

    output = capsys.readouterr()
    assert (tmp_path / '.tskel.txt').is_file()
    assert bool(output.err) is not quiet
    assert bool(output.out) is not quiet


@pytest.mark.parametrize('settings,args,destination', [
    ('file: chosen.txt\n', ['--segment'], 'chosen.txt'),
    ('file: true\n', ['--segment'], '.tskel.txt'),
    ('file: false\n', ['--segment', '--file', 'chosen.txt'], 'chosen.txt'),
])
def test_segment_keeps_selected_destination(tmp_path: Path, monkeypatch, capsys, settings: str, args: list[str], destination: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text(settings, encoding='utf-8')
    (tmp_path / 'sample.py').write_text('class Repo: pass\n', encoding='utf-8')

    cli.main(['sample.py', *args])

    output = capsys.readouterr()
    assert (tmp_path / destination).is_file()
    assert 'Automatically enabled' not in output.err


def test_yaml_segment_alone_keeps_display(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text('segment: 1\nfile: false\n', encoding='utf-8')
    (tmp_path / 'sample.py').write_text('class Repo: pass\n', encoding='utf-8')

    cli.main(['sample.py'])

    output = capsys.readouterr()
    assert 'class Repo:' in output.out
    assert 'Automatically enabled' not in output.err
    assert not (tmp_path / '.tskel.txt').exists()


def test_argument_generation_resolves_segment_without_io(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'sample.py').write_text('class Repo: pass\n', encoding='utf-8')

    settings = parse_configuration(['sample.py', '--segment', '--format', 'mermaid'])
    result = generate_from_args(['sample.py', '--segment'])

    assert settings.file == '.tskel.mmd'
    assert len(result.partitions) == 1
    assert '[_root.txt](.tskel/_root.txt)' in result.document
    assert not (tmp_path / '.tskel.txt').exists()
    assert capsys.readouterr() == ('', '')


def test_json_auto_file_rejects_positive_segmentation(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as error:
        cli.main(['missing.py', '--segment', '--format', 'json'])

    assert error.value.code == 1
    output = capsys.readouterr()
    assert 'JSON output does not support segmented output' in output.err
    assert output.out == ''
    assert not (tmp_path / '.tskel.json').exists()


@pytest.mark.parametrize('output_format,extension,depth', [
    ('plantuml', 'puml', '1'), ('mermaid', 'mmd', '1'), ('json', 'json', '0'),
])
def test_auto_file_uses_selected_format(tmp_path: Path, monkeypatch, capsys, output_format: str, extension: str, depth: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'sample.py').write_text('class Repo: pass\n', encoding='utf-8')

    cli.main(['sample.py', '--segment', depth, '--format', output_format])

    output = capsys.readouterr()
    assert (tmp_path / f'.tskel.{extension}').is_file()
    assert output.err.startswith(f'Automatically enabled --file .tskel.{extension}')
