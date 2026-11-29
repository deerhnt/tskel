"""Verify Unicode at the redirected CLI stream boundary."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]


def _run_redirected(args: list[str], tmp_path: Path) -> tuple[int, bytes, bytes]:
    """Run the CLI with CP932 streams and stdout redirected to a real file."""
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'cp932:strict'
    env['PYTHONPATH'] = str(ROOT / 'src')
    output = tmp_path / 'redirected.log'
    with output.open('wb') as stream:
        result = subprocess.run(
            [sys.executable, '-c', 'from tskel.cli import main; main()', *args],
            cwd=tmp_path, env=env, stdout=stream, stderr=subprocess.PIPE,
        )
    return result.returncode, output.read_bytes(), result.stderr


# Request: Redirected output fails to encode an em dash under CP932.
@pytest.mark.parametrize('output_format', ['text', 'json', 'plantuml', 'mermaid'])
@pytest.mark.parametrize('quiet', [False, pytest.param(True, marks=pytest.mark.detailed)])
def test_redirected_document_preserves_unicode(tmp_path: Path, output_format: str, quiet: bool):
    source = tmp_path / 'sample.py'
    source.write_text('"""Outline \u2014 caf\u00e9."""\nclass Example: pass\n', encoding='utf-8')
    args = ['sample.py', '--format', output_format]
    if quiet:
        args.append('--quiet')

    code, stdout, stderr = _run_redirected(args, tmp_path)

    assert code == 0, stderr
    assert b'\r\n' not in stdout
    assert b'\r\n' not in stderr
    document = stdout.decode('utf-8')
    assert 'Outline \u2014 caf\u00e9.' in document
    assert document.replace('\r\n', '\n').endswith('\n\n')
    if output_format == 'json':
        assert json.loads(document)['files'][0]['class_names'] == ['Example']
    assert bool(stderr) is not quiet
    assert 'Error:' not in stderr.decode('utf-8')


def test_redirected_file_summary_preserves_unicode(tmp_path: Path):
    source = tmp_path / 'source\u2014.py'
    source.write_text('class Example: pass\n', encoding='utf-8')

    code, stdout, stderr = _run_redirected([source.name, '--file', 'outline\u2014.txt'], tmp_path)

    assert code == 0, stderr
    assert 'Output file: outline\u2014.txt' in stdout.decode('utf-8')
    assert 'Source path: source\u2014.py' in stderr.decode('utf-8')
    assert 'class Example' in (tmp_path / 'outline\u2014.txt').read_text(encoding='utf-8')


def test_redirected_error_preserves_unicode(tmp_path: Path):
    code, stdout, stderr = _run_redirected(['missing\u2014.py'], tmp_path)

    assert code == 1
    assert stdout == b''
    message = stderr.decode('utf-8')
    assert 'missing\u2014.py' in message
    assert 'Error:' in message
    assert 'Traceback' not in message
