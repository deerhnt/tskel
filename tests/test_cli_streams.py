"""Verify CLI stream contents, successful exit behavior, and block ordering."""

from pathlib import Path
import os
import subprocess
import sys
from typing import TextIO

import pytest

from tskel import GenerationResult, GeneratorConfig, cli, generate_from_args
from tskel.output.cli_output import CliOutput
from tskel.output.report import CliReportFormatter, FileWriter


# Request: Write UTF-8 text with LF endings on both supported platforms.
def test_file_writer_preserves_utf8_lf_bytes(tmp_path):
    contents = 'Outline caf\u00e9\nSecond line\n'
    single = tmp_path / 'single.txt'
    partition = tmp_path / 'parts' / 'outline.txt'
    writer = FileWriter()

    writer.write(contents, str(single))
    writer.write_files([(str(partition), contents)])

    assert single.read_bytes() == contents.encode('utf-8')
    assert partition.read_bytes() == contents.encode('utf-8')


# Request: Share operational stderr output across display and file-output modes.
@pytest.mark.parametrize('format_name', ['text', 'mermaid', 'plantuml'])
@pytest.mark.parametrize('segmented', [False, True])
def test_file_output_reuses_display_operational_summary(tmp_path: Path, monkeypatch, capsys, format_name: str, segmented: bool):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    args = ['source.py', '--format', format_name]

    cli.main(args)
    displayed = capsys.readouterr()
    file_args = [*args, '--file', 'context.txt']
    if segmented:
        file_args.append('--segment=1')

    cli.main(file_args)
    written = capsys.readouterr()

    assert written.err == displayed.err
    assert written.err.startswith('Completed generating the code outline.\n\nFormat: ')
    assert 'Style: auto\nSource files: 1 files / 0.02 KB\nSource path: source.py\n\n' in written.err
    assert 'Output file:' not in written.err
    assert written.out.startswith('Output file: context.txt\nOutput directory: ./\n')
    assert 'Output files:' in written.out
    assert 'Completed generating' not in written.out
    assert 'Format:' not in written.out
    assert 'Source files:' not in written.out
    assert 'Source path:' not in written.out


# Request: Group source details and separate the output -> source paths directly follow source size.
@pytest.mark.parametrize('file', [False, True])
def test_source_details_end_with_a_blank_line_before_stdout(tmp_path: Path, monkeypatch, capsys, file: bool):
    monkeypatch.chdir(tmp_path)
    config = GeneratorConfig(paths=['source.py'], file='context.txt' if file else None)
    generation = GenerationResult('@startuml\n@enduml', 'Source files: 1 files / 1.00 KB', 1, [], 1024)

    CliOutput(CliReportFormatter(), FileWriter()).emit(config, generation)

    output = capsys.readouterr()
    assert 'Source files: 1 files / 1.00 KB\nSource path: source.py\n\n' in output.err
    assert not output.err.endswith('\n\n\n')
    assert output.out.startswith('Output file:' if file else '@startuml')


# Request: Leave one blank line after output -> normalize trailing newlines once at the CLI boundary.
@pytest.mark.parametrize('ending', ['', '\n', '\n\n', '\n\n\n', '\r\n'])
@pytest.mark.parametrize('file', [False, True])
def test_stdout_ends_with_exactly_one_blank_line(tmp_path: Path, monkeypatch, capsys, ending: str, file: bool):
    monkeypatch.chdir(tmp_path)
    document = 'document' + ending
    generation = GenerationResult(document, 'Source files: 1 files', 1, [], 8)
    config = GeneratorConfig(file='context.txt' if file else None)

    CliOutput(CliReportFormatter(), FileWriter()).emit(config, generation)

    output = capsys.readouterr()
    assert output.out.endswith('\n\n')
    assert not output.out.endswith('\n\n\n')
    if file:
        expected_bytes = document.encode('utf-8')
        assert (tmp_path / 'context.txt').read_bytes() == expected_bytes
    else:
        assert output.out == 'document\n\n'


# Request: Generated output stays on stdout -> preserve document content with one final blank line.
@pytest.mark.parametrize('format_name', ['text', 'mermaid', 'plantuml'])
def test_display_emits_document_and_status_on_separate_streams(tmp_path: Path, monkeypatch, capsys, format_name: str):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    args = [str(source), '--format', format_name]
    expected = generate_from_args(args)

    cli.main(args)

    output = capsys.readouterr()
    assert output.out == expected.document.rstrip('\r\n') + '\n\n'
    assert output.err.startswith('Completed generating the code outline.\n\nFormat: ')
    assert f'Format: {format_name}\nStyle: auto\nSource files: 1 files / 0.02 KB' in output.err
    assert 'Source path: source.py' in output.err
    assert 'Output file:' not in output.err
    assert list(tmp_path.iterdir()) == [source]


# Request: Written-file summaries stay on stdout -> operational status is not repeated.
@pytest.mark.parametrize('format_name', ['text', 'mermaid', 'plantuml'])
@pytest.mark.parametrize('segmented', [False, True])
def test_file_output_separates_write_summary(tmp_path: Path, monkeypatch, capsys, format_name: str, segmented: bool):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    args = [str(source), '--format', format_name, '--file', 'context.txt']
    if segmented:
        args.append('--segment=1')

    cli.main(args)

    output = capsys.readouterr()
    assert output.err.startswith('Completed generating the code outline.\n\nFormat: ')
    assert f'Format: {format_name}' in output.err
    assert 'Source files: 1 files' in output.err
    assert 'Output file:' not in output.err
    assert output.out.startswith('Output file: context.txt\nOutput directory: ./\n')
    assert f'Output files: {2 if segmented else 1}' in output.out
    assert ('Partition directory: .tskel/\n' in output.out) == segmented
    for field in ['Completed generating the code outline.', 'Format:', 'Style:', 'Source files:', 'Source path:', 'class Repo']:
        assert field not in output.out
    assert (tmp_path / 'context.txt').is_file()


# Request: Avoid frequent stream switches -> emit one flushed block per stream in order.
@pytest.mark.parametrize('file', [False, True])
def test_cli_emits_stderr_block_before_stdout_block(tmp_path: Path, monkeypatch, capsys, file: bool):
    monkeypatch.chdir(tmp_path)
    original_print = print
    calls: list[tuple[TextIO | None, bool]] = []

    def record(message: str, *, file: TextIO | None = None, end: str = '\n', flush: bool = False) -> None:
        calls.append((file, flush))
        original_print(message, file=file, end=end, flush=flush)

    monkeypatch.setattr('builtins.print', record)
    config = GeneratorConfig(paths=['source.py'], file='context.txt' if file else None)
    generation = GenerationResult('document\n', 'Source files: 1 files / 1.00 KB', 1, [], 1024)

    CliOutput(CliReportFormatter(), FileWriter()).emit(config, generation)

    output = capsys.readouterr()
    assert calls == [(sys.stderr, True), (None, True)]
    assert output.err.startswith('Completed generating the code outline.')
    assert output.out.startswith('Output file:') if file else output.out == generation.document.rstrip('\r\n') + '\n\n'


# Request: A failed write has no success summary -> keep stdout empty and report the error.
def test_failed_write_does_not_emit_success(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')

    with pytest.raises(SystemExit) as error:
        cli.main([str(source), '--file', 'missing/context.txt'])

    output = capsys.readouterr()
    assert error.value.code == 1
    assert output.out == ''
    assert output.err.startswith('Error:')
    assert 'Completed generating the code outline.' not in output.err


# Request: Nonempty stderr is normal -> successful subprocesses retain exit code zero.
def test_nonempty_stderr_does_not_change_success_status(tmp_path: Path):
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    result = subprocess.run([sys.executable, '-m', 'tskel.cli', str(source)],
                            cwd=tmp_path, capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    assert result.stderr.startswith('Completed generating the code outline.\n\nFormat: ')
    assert result.stdout.startswith('## source.py')
