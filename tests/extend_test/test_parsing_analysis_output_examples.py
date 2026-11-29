"""Run standalone API samples without executing analyzed source code."""

import importlib.util
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / 'examples/extends'
PROGRAMS = {
    'inspect_tree': 'parsing',
    'inspect_function': 'parsing',
    'inspect_syntax_errors': 'parsing',
    'reuse_parsed_tree': 'analysis',
    'extract_structure': 'analysis',
    'generate_text': 'output',
    'read_json': 'output',
    'generate_with_config': 'output',
    'generate_from_yaml': 'output',
    'custom_report': 'output',
    'save_partitions': 'output',
}


def test_sample_runs_as_module_from_project_root():
    """The documented module form resolves the examples in their new location."""
    env = os.environ.copy()
    env['PYTHONPATH'] = str(ROOT / 'src')
    result = subprocess.run(
        [sys.executable, '-m', 'examples.extends.parsing.inspect_tree'],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding='utf-8',
    )
    assert result.returncode == 0, result.stderr
    assert 'greet' in result.stdout


# Request: Create runnable sample files -> imports must have no output side effects.
@pytest.mark.parametrize('name', PROGRAMS)
def test_sample_import_is_inert(name, tmp_path, monkeypatch, capsys):
    path = SAMPLES / PROGRAMS[name] / (name + '.py')
    assert path.is_file(), f'Parsing, analysis, or output example missing: {path.name}'
    monkeypatch.chdir(tmp_path)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.main)
    assert capsys.readouterr() == ('', '')
    assert list(tmp_path.iterdir()) == []


# Request: Samples must work outside the project directory -> execute each program.
@pytest.mark.parametrize(('name', 'expected'), [
    ('inspect_tree', 'greet'), ('reuse_parsed_tree', 'Calculator'),
    pytest.param('inspect_function', 'value int 1', marks=pytest.mark.detailed),
    ('inspect_syntax_errors', 'has_error: True'),
    ('generate_text', 'Calculator'),
    pytest.param('read_json', 'Classes: Base, Calculator', marks=pytest.mark.detailed),
    pytest.param('generate_with_config', 'classDiagram', marks=pytest.mark.detailed),
    pytest.param('generate_from_yaml', 'Calculator', marks=pytest.mark.detailed),
    pytest.param('extract_structure', 'Calculator', marks=pytest.mark.detailed),
    ('save_partitions', 'index.txt'),
    pytest.param('custom_report', 'Application report', marks=pytest.mark.detailed),
])
def test_sample_runs_from_another_directory(name, expected, tmp_path):
    path = SAMPLES / PROGRAMS[name] / (name + '.py')
    assert path.is_file(), f'Parsing, analysis, or output example missing: {path.name}'
    env = os.environ.copy()
    env['PYTHONPATH'] = str(ROOT / 'src')
    arguments = [str(tmp_path / 'output')] if name == 'save_partitions' else []
    result = subprocess.run([sys.executable, str(path), *arguments], cwd=tmp_path,
                            env=env, capture_output=True, text=True, encoding='utf-8')
    assert result.returncode == 0, result.stderr
    assert result.stderr == ''
    assert expected in result.stdout
    if name == 'save_partitions':
        output = tmp_path / 'output'
        index = (output / 'index.txt').read_text(encoding='utf-8')
        assert 'parts/_root.txt' in index
        assert 'Calculator' in (output / 'parts/_root.txt').read_text(encoding='utf-8')
    else:
        assert list(tmp_path.iterdir()) == []


# Request: Add a report_builder sample -> customize reports without changing generated data.
def test_custom_report_preserves_generation_data():
    from tskel import create_generator

    path = SAMPLES / 'output' / 'custom_report.py'
    assert path.is_file(), f'Parsing, analysis, or output example missing: {path.name}'
    spec = importlib.util.spec_from_file_location('custom_report', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    inputs = [str(ROOT / 'examples' / 'basic' / 'sample.py')]
    standard = create_generator().generate_with_report(inputs)
    custom = create_generator(report_builder=module.ApplicationReportBuilder()).generate_with_report(inputs)

    assert custom.report == 'Application report\n' + standard.report
    assert custom.document == standard.document
    assert custom.processed_file_count == standard.processed_file_count == 1
    assert custom.class_names == standard.class_names
    assert custom.total_size_bytes == standard.total_size_bytes == (ROOT / 'examples' / 'basic' / 'sample.py').stat().st_size
