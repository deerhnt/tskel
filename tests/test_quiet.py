"""Verify quiet configuration and suppression of successful CLI messages."""

from pathlib import Path

import pytest

from tskel import cli, generate_from_args, parse_configuration
from tskel.configuration import CliOverrides, ConfigurationError, ConfigurationLoader


# Request: Suppress command messages -> quiet display retains generated content only.
@pytest.mark.parametrize('format_name', ['text', 'mermaid', 'plantuml', 'json'])
@pytest.mark.parametrize('yaml_setting', [False, True])
def test_quiet_display_retains_generated_output(tmp_path: Path, monkeypatch, capsys, format_name: str, yaml_setting: bool):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')
    args = ['source.py', '--format', format_name]
    if yaml_setting:
        (tmp_path / 'tskel.yaml').write_text('quiet: true\n', encoding='utf-8')
    else:
        args.append('--quiet')
    expected = generate_from_args(args)

    cli.main(args)

    output = capsys.readouterr()
    assert output.err == ''
    assert output.out == expected.document.rstrip('\r\n') + '\n\n'


# Request: Suppress every success message -> quiet file output still writes its files.
@pytest.mark.parametrize('segmented', [False, True])
@pytest.mark.parametrize('format_name', ['text', 'mermaid', 'plantuml'])
def test_quiet_file_output_is_silent(tmp_path: Path, monkeypatch, capsys, segmented: bool, format_name: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')
    args = ['source.py', '--quiet', '--file', 'context.txt', '--format', format_name]
    if segmented:
        args.append('--segment=1')

    cli.main(args)

    assert capsys.readouterr() == ('', '')
    assert (tmp_path / 'context.txt').is_file()
    if segmented:
        assert len(list((tmp_path / '.tskel').iterdir())) == 1


# Request: Use default settings -> command messages remain enabled unless quiet is selected.
def test_quiet_defaults_to_false(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    assert parse_configuration([]).quiet is False


# Request: YAML and CLI support -> a CLI flag overrides false and omission retains YAML.
def test_quiet_cli_and_yaml_precedence(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    settings = tmp_path / 'tskel.yaml'
    settings.write_text('quiet: false\n', encoding='utf-8')
    assert parse_configuration(['--quiet']).quiet is True
    settings.write_text('quiet: true\n', encoding='utf-8')
    assert parse_configuration([]).quiet is True


# Request: YAML configuration remains strict -> reject nonboolean quiet values.
@pytest.mark.parametrize('value', ['"true"', '0', 'null', '[]'])
def test_quiet_yaml_requires_boolean(tmp_path: Path, monkeypatch, value: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'tskel.yaml').write_text(f'quiet: {value}\n', encoding='utf-8')

    with pytest.raises(ConfigurationError, match='quiet.*must be a boolean'):
        parse_configuration([])


# Request: Preserve explicit configuration overrides -> Python can turn YAML quiet off.
def test_python_override_can_disable_yaml_quiet(tmp_path: Path):
    settings = tmp_path / 'settings.yaml'
    settings.write_text('quiet: true\n', encoding='utf-8')

    config = ConfigurationLoader().load(CliOverrides(config=str(settings), quiet=False))

    assert config.quiet is False


# Request: Quiet suppresses routine messages -> actionable failures retain their exit codes.
@pytest.mark.parametrize(('args', 'code'), [(['missing.py', '--quiet'], 1), (['--quiet', '--unknown-option'], 2)])
def test_quiet_keeps_errors_visible(tmp_path: Path, monkeypatch, capsys, args: list[str], code: int):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as error:
        cli.main(args)

    assert error.value.code == code
    output = capsys.readouterr()
    assert output.out == ''
    assert 'Error:' in output.err if code == 1 else 'unrecognized arguments' in output.err


# Request: Explicit help remains usable -> quiet does not hide a requested usage guide.
def test_quiet_keeps_requested_help_visible(capsys):
    cli.main(['--quiet', '--help'])

    output = capsys.readouterr()
    assert '--quiet' in output.out
    assert output.err == ''
