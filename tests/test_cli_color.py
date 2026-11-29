"""Verify opt-in CLI colors without changing generated documents."""

from pathlib import Path
import re

import pytest

from tskel import cli, generate_from_args, parse_configuration
from tskel.configuration import ConfigurationError
from tskel.integration.extensions import OutputTransform
from test_cli_encoding import _run_redirected


# Request: Add a no-value --color flag, disabled by default.
def test_color_is_explicit_opt_in(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    assert parse_configuration([]).color is False
    assert parse_configuration(['--color']).color is True


# Request: Color semantic headings and declarations across language styles.
@pytest.mark.parametrize('style', ['auto', 'simple', 'java'])
def test_color_preserves_plain_outline(tmp_path: Path, monkeypatch, capsys, style: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text(
        'class Repo:\n'
        '    """Repository documentation."""\n'
        '    LIMIT: int = 3\n'
        '    def save(self, value: int) -> int:\n'
        '        """Save documentation."""\n'
        '        return value\n'
        '\ndef run():\n    return Repo()\n', encoding='utf-8',
    )
    args = ['source.py', '--style', style]
    cli.main(args)
    plain = capsys.readouterr()
    cli.main([*args, '--color'])
    colored = capsys.readouterr()

    assert '\x1b[' not in plain.out + plain.err
    assert colored.err == plain.err
    assert re.sub(r'\x1b\[[0-9;]*m', '', colored.out) == plain.out
    assert '\x1b[1;35m## source.py\x1b[0m\n' in colored.out
    for token, color in [('Repo', '1;34'), ('save', '32'), ('run', '32'), ('LIMIT', '33')]:
        line = next(line for line in colored.out.splitlines() if token in line and 'documentation' not in line)
        assert line.startswith(f'\x1b[{color}m')
        assert line.endswith('\x1b[0m')
    for line in colored.out.splitlines():
        if 'documentation' in line:
            assert line.startswith('\x1b[2m')
            assert line.endswith('\x1b[0m')


# Request: Quiet preserves requested outline colors, including redirected stdout.
def test_quiet_color_is_emitted_to_captured_stdout(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')

    cli.main(['source.py', '--quiet', '--color'])

    output = capsys.readouterr()
    assert output.err == ''
    assert '\x1b[1;34mclass Repo:\x1b[0m' in output.out


# Request: File and non-text output stay plain when --color is requested.
@pytest.mark.parametrize('format_name', ['text', 'json', 'plantuml', 'mermaid'])
@pytest.mark.parametrize('file_output', [False, True])
def test_color_respects_output_boundaries(tmp_path: Path, monkeypatch, capsys, format_name: str, file_output: bool):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('"""File documentation."""\nclass Repo: pass\n', encoding='utf-8')
    args = ['source.py', '--format', format_name]
    expected = generate_from_args(args).document
    if file_output:
        args.extend(['--file', 'result.txt'])

    result = generate_from_args([*args, '--color'])
    assert result.document == expected
    cli.main([*args, '--color'])
    output = capsys.readouterr()

    assert '\x1b[' not in output.err
    if file_output:
        assert (tmp_path / 'result.txt').read_text(encoding='utf-8') == expected
        assert '\x1b[' not in output.out
    elif format_name != 'text':
        assert output.out == expected.rstrip('\r\n') + '\n\n'


# Request: Color is a CLI presentation option, not a YAML configuration key.
def test_yaml_color_is_rejected(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text('color: true\n', encoding='utf-8')

    with pytest.raises(ConfigurationError, match='color'):
        parse_configuration([])


# Request: Properties use the attribute color, not the method color.
@pytest.mark.parametrize('style', ['auto', 'simple', 'java'])
def test_property_uses_attribute_color(tmp_path: Path, monkeypatch, capsys, style: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text(
        'class Repo:\n    @property\n    def size(self) -> int:\n        return 3\n', encoding='utf-8',
    )

    cli.main(['source.py', '--style', style, '--color'])

    line = next(line for line in capsys.readouterr().out.splitlines() if 'size' in line)
    assert line.startswith('\x1b[33m')
    assert line.endswith('\x1b[0m')


# Request: Class, struct, interface, enum, constructor, method, and attribute colors.
@pytest.mark.parametrize(('suffix', 'source', 'containers', 'callables', 'attributes'), [
    ('.java', 'interface Reader {} '
     'class Repo { public static final int LIMIT = 3; public int count; '
     'public Repo(int value) { count = value; } public int read() { return count; } }',
     ['interface Reader', 'class Repo'], ['Repo(int', 'read('], ['LIMIT']),
    ('.cs', 'interface Reader {} enum Mode { ON, OFF } '
     'struct Point { public const int LIMIT = 3; public int X; public int Size { get; set; } '
     'public Point(int value) { X = value; } public int Read() { return X; } }',
     ['interface Reader', 'enum Mode', 'struct Point'], ['Point(int', 'Read('], ['LIMIT']),
])
def test_native_declaration_categories(
    tmp_path: Path, monkeypatch, capsys, suffix: str, source: str,
    containers: list[str], callables: list[str], attributes: list[str],
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / f'source{suffix}').write_text(source, encoding='utf-8')
    args = [f'source{suffix}', '--quiet']
    plain = generate_from_args(args).document.rstrip('\r\n') + '\n\n'

    cli.main([*args, '--color'])

    output = capsys.readouterr().out
    assert re.sub(r'\x1b\[[0-9;]*m', '', output) == plain
    for tokens, color in [(containers, '1;34'), (callables, '32'), (attributes, '33')]:
        for token in tokens:
            line = next(line for line in output.splitlines() if token in line)
            assert line.startswith(f'\x1b[{color}m'), line
            assert line.endswith('\x1b[0m'), line


# Request: Explicit --color emits ANSI escapes even with real stdout redirection.
def test_color_survives_real_redirection(tmp_path: Path):
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')

    code, stdout, stderr = _run_redirected(['source.py', '--color', '--quiet'], tmp_path)

    assert code == 0
    assert stderr == b''
    assert b'\x1b[1;34mclass Repo:\x1b[0m' in stdout


class PrefixTransform(OutputTransform):
    """Record plain transform inputs while adding a document prefix."""

    def __init__(self) -> None:
        self.inputs: list[str] = []

    def transform(self, output: str, output_format: str) -> str:
        """Retain the received output and shift all rendered lines."""
        self.inputs.append(output)
        return 'Transformed outline\n' + output


# Request: Library APIs and output transforms remain free of CLI color codes.
def test_transform_receives_plain_output_before_cli_colors(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')
    transform = PrefixTransform()
    args = ['source.py', '--quiet', '--color']

    library_result = generate_from_args(args, output_transform=transform)
    cli.main(args, output_transform=transform)

    output = capsys.readouterr().out
    assert all('\x1b[' not in document for document in transform.inputs)
    assert '\x1b[' not in library_result.document
    assert output.startswith('Transformed outline\n\x1b[1;35m## source.py\x1b[0m\n')
    assert '\x1b[1;34mclass Repo:\x1b[0m' in output
    assert re.sub(r'\x1b\[[0-9;]*m', '', output) == library_result.document.rstrip('\r\n') + '\n\n'


# Request: Dim comments while leaving search results and relation evidence unchanged.
def test_color_uses_metadata_after_search_and_relation_insertions(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text(
        'relation:\n  enable: true\n'
        'comment_tag:\n  disable_lines: true\n'
        'find_rules:\n  - id: declarations\n    title: Source matches\n'
        '    pattern: "class Repo:"\n    target: all\n    disable_lines: true\n', encoding='utf-8',
    )
    (tmp_path / 'source.py').write_text(
        '"""Module documentation.\nSecond line."""\n'
        '# TODO: class Repo:\n'
        'class Repo:\n    def save(self):\n        return 1\n'
        'class Client:\n    def __init__(self, value):\n        self.repo = Repo()\n', encoding='utf-8',
    )
    (tmp_path / 'other.py').write_text('class Other:\n    def run(self):\n        return 1\n', encoding='utf-8')
    args = ['source.py', 'other.py', '--quiet']
    plain = generate_from_args(args).document.rstrip('\r\n') + '\n\n'

    cli.main([*args, '--color'])

    output = capsys.readouterr().out
    assert re.sub(r'\x1b\[[0-9;]*m', '', output) == plain
    assert '\nclass Repo:\n' in output
    assert '\x1b[1;34mclass Repo:\x1b[0m' in output
    assert '\x1b[1;34mclass Other:\x1b[0m' in output
    assert '\x1b[1;35m## other.py\x1b[0m' in output
    assert any('new Repo' in line for line in output.splitlines())
    for line in output.splitlines():
        if any(token in line for token in ['TODO', 'documentation', 'Second line']):
            assert line.startswith('\x1b[2m'), line
            assert line.endswith('\x1b[0m'), line
        if any(token in line for token in ['new Repo', 'Source matches', 'References']):
            assert '\x1b[' not in line, line


# Request: Comments use faint text without changing plain content or declarations.
@pytest.mark.parametrize('style', ['auto', 'simple', 'java'])
def test_comments_are_dim_across_scopes(tmp_path: Path, monkeypatch, capsys, style: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text(
        '"""Module documentation.\nModule continuation."""\n'
        'class Repo:\n'
        '    """Class documentation."""\n'
        '    # Constant documentation.\n'
        '    LIMIT: int = 3\n'
        '    # Method documentation.\n'
        '    @property\n'
        '    def size(self) -> int:\n'
        '        return 3\n'
        '    def read(self) -> int:\n'
        '        """Body documentation."""\n'
        '        return 3\n', encoding='utf-8',
    )
    args = ['source.py', '--style', style, '--quiet']
    plain = generate_from_args(args).document.rstrip('\r\n') + '\n\n'

    cli.main([*args, '--color'])

    output = capsys.readouterr()
    assert output.err == ''
    assert re.sub(r'\x1b\[[0-9;]*m', '', output.out) == plain
    for token in ['Module documentation', 'Module continuation', 'Class documentation',
                  'Constant documentation', 'Method documentation', 'Body documentation']:
        lines = [line for line in output.out.splitlines() if token in line]
        assert lines, token
        assert all(line.startswith('\x1b[2m') and line.endswith('\x1b[0m') for line in lines), lines
    assert '\x1b[1;34mclass Repo' in output.out
    assert '\x1b[2m\x1b[1;34m' not in output.out


# Request: Displayed native block comments use the same faint style as docstrings.
@pytest.mark.parametrize('style', ['auto', 'simple'])
@pytest.mark.parametrize(('suffix', 'method'), [('.java', 'public int read() { return 1; }'),
                                               ('.js', 'read() { return 1; }')])
def test_native_block_comments_are_dim(tmp_path: Path, monkeypatch, capsys, style: str, suffix: str, method: str):
    monkeypatch.chdir(tmp_path)
    source = '/** Class documentation.\n * Continuation.\n */\nclass Repo {\n' + \
             '  /** Method documentation. */\n  ' + method + '\n}\n'
    (tmp_path / f'source{suffix}').write_text(source, encoding='utf-8')
    args = [f'source{suffix}', '--style', style, '--quiet']
    plain = generate_from_args(args).document.rstrip('\r\n') + '\n\n'

    cli.main([*args, '--color'])

    output = capsys.readouterr().out
    assert re.sub(r'\x1b\[[0-9;]*m', '', output) == plain
    for token in ['Class documentation', 'Continuation', 'Method documentation']:
        line = next(line for line in output.splitlines() if token in line)
        assert line.startswith('\x1b[2m'), line
        assert line.endswith('\x1b[0m'), line


# Request: Saved segmented documents and destination summaries contain no ANSI codes.
def test_segmented_color_output_stays_plain(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')

    cli.main(['source.py', '--color', '--segment=1', '--file', 'index.txt'])

    output = capsys.readouterr()
    assert '\x1b[' not in output.out + output.err
    assert '\x1b[' not in (tmp_path / 'index.txt').read_text(encoding='utf-8')
    partitions = list((tmp_path / '.tskel').glob('*.txt'))
    assert partitions
    assert all('\x1b[' not in path.read_text(encoding='utf-8') for path in partitions)


# Request: Help and errors remain plain even when color is requested.
def test_color_does_not_style_help_or_errors(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cli.main(['--color', '--help'])
    help_output = capsys.readouterr()
    assert '--color' in help_output.out
    assert '\x1b[' not in help_output.out + help_output.err

    with pytest.raises(SystemExit) as error:
        cli.main(['missing.py', '--color'])
    assert error.value.code == 1
    output = capsys.readouterr()
    assert 'Error:' in output.err
    assert '\x1b[' not in output.out + output.err