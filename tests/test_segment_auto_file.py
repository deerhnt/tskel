"""Verify explicit CLI segmentation selects file output when needed."""

from pathlib import Path

import pytest

from tskel import Segment, cli, generate_from_args, parse_configuration


def test_cli_segment_modes_share_one_enum_type(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    modes = [parse_configuration([f'--segment={value}']).segment for value in ('0', '1', '2', '3', '4', '5', 'file')]

    expected = (Segment.NONE, Segment.DEPTH_1, Segment.DEPTH_2, Segment.DEPTH_3,
                Segment.DEPTH_4, Segment.DEPTH_5, Segment.FILE)
    for mode, member in zip(modes, expected, strict=True):
        assert mode is member


@pytest.mark.parametrize('args', [['--segment'], ['--segment', '1'], ['--segment=1'], ['--segment', '0']])
def test_segment_selects_default_file(tmp_path: Path, monkeypatch, capsys, args: list[str]):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'sample.py').write_text('class Repo: pass\n', encoding='utf-8')

    cli.main(['sample.py', *args])

    output = capsys.readouterr()
    assert output.err.startswith('Automatically enabled --output .tskel.txt because --segment was specified.\n\n')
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


@pytest.mark.parametrize('segment', ['--segment', '--segment=file'])
def test_json_auto_file_rejects_segmentation(tmp_path: Path, monkeypatch, capsys, segment: str):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as error:
        cli.main(['missing.py', segment, '--format', 'json'])

    assert error.value.code == 1
    output = capsys.readouterr()
    assert 'JSON output does not support segmented output' in output.err
    assert output.out == ''
    assert not (tmp_path / '.tskel.json').exists()


@pytest.mark.parametrize('output_format,extension,depth', [
    ('plantuml', 'puml', '1'), ('mermaid', 'mmd', '1'), ('json', 'json', '0'),
    ('plantuml', 'puml', 'file'), ('mermaid', 'mmd', 'file'),
])
def test_auto_file_uses_selected_format(tmp_path: Path, monkeypatch, capsys, output_format: str, extension: str, depth: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'sample.py').write_text('class Repo: pass\n', encoding='utf-8')

    cli.main(['sample.py', '--segment', depth, '--format', output_format])

    output = capsys.readouterr()
    assert (tmp_path / f'.tskel.{extension}').is_file()
    assert output.err.startswith(f'Automatically enabled --output .tskel.{extension}')
    if depth == 'file':
        assert (tmp_path / '.tskel' / f'sample.py.{extension}').is_file()
        assert f'.tskel/sample.py.{extension}' in (tmp_path / f'.tskel.{extension}').read_text(encoding='utf-8')


@pytest.mark.parametrize('depth', [2, 3, 4, 5])
def test_segment_depth_preserves_shallow_groups(tmp_path: Path, monkeypatch, depth: int):
    monkeypatch.chdir(tmp_path)
    parents = ('a', 'a/b/c/d/e/f')
    for parent in parents:
        path = tmp_path / parent / 'sample.py'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('class Repo: pass\n', encoding='utf-8')

    cli.main([f'--segment={depth}'])

    output = tmp_path / '.tskel'
    deep_group = '/'.join(parents[1].split('/')[:depth])
    assert {path.relative_to(output).as_posix() for path in output.rglob('*.txt')} == {
        'a.txt', f'{deep_group}.txt',
    }
    for source, partition in zip(parents, ('a.txt', f'{deep_group}.txt')):
        assert f'## {source}/sample.py' in (output / partition).read_text(encoding='utf-8')
        assert f'(.tskel/{partition})' in (tmp_path / '.tskel.txt').read_text(encoding='utf-8')


@pytest.mark.parametrize('args,index_path,prefix', [
    (['--segment=file'], '.tskel.txt', '.tskel'),
    (['--segment', 'file', '--file=custom/index.txt'], 'custom/index.txt', '../.tskel'),
])
def test_segment_file_keeps_source_paths(tmp_path: Path, monkeypatch, args: list[str], index_path: str, prefix: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'abc').mkdir()
    sources = {
        'sample.py': 'class Root: pass\n',
        'abc/sample.py': 'class Nested: pass\n',
        'abc/sample.js': 'class JavaScript {}\n',
    }
    for path, code in sources.items():
        (tmp_path / path).write_text(code, encoding='utf-8')

    cli.main(args)

    output = tmp_path / '.tskel'
    assert {path.relative_to(output).as_posix() for path in output.rglob('*.txt')} == {
        f'{path}.txt' for path in sources
    }
    index = (tmp_path / index_path).read_text(encoding='utf-8')
    for path in sources:
        document = (output / f'{path}.txt').read_text(encoding='utf-8')
        assert [line for line in document.splitlines() if line.startswith('## ')] == [f'## {path}']
        assert f'({prefix}/{path}.txt)' in index
