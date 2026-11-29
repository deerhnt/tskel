"""Verify shared source statistics and destination-specific status fields."""

from pathlib import Path

import pytest

from tskel import ExtractionResult
from tskel.output.report import ReportBuilder


# Request: Combine source count and size -> emit one compact summary line.
@pytest.mark.parametrize('size', [0, 1024])
def test_report_combines_source_count_and_size(size: int):
    report, count, classes, total = ReportBuilder().build([
        ExtractionResult('source.py', [], [], False, [], size),
    ])

    assert report == f'Source files: 1 files / {size / 1024:.2f} KB'
    assert count == 1
    assert classes == []
    assert total == size


# Request: Hide file fields for display -> retain them for written and segmented output.
@pytest.mark.parametrize('mode', ['display', 'file', 'segment'])
def test_status_shows_destinations_only_for_file_output(tmp_path: Path, mode: str):
    output_file = 'stdout' if mode == 'display' else str(tmp_path / 'context.txt')
    status = ReportBuilder().build_status(
        output_file, ['source.py'], 'Source files: 1 files / 1.00 KB',
        output_file_count=0 if mode == 'display' else (2 if mode == 'segment' else 1),
        partition_directory=str(tmp_path / 'parts') if mode == 'segment' else None,
    )

    if mode == 'display':
        assert 'Output file:' not in status
        assert 'Output directory:' not in status
        assert 'Output files:' not in status
        assert 'Partition directory:' not in status
    else:
        assert 'Output file: context.txt' in status
        assert 'Output directory:' in status
        assert f'Output files: {2 if mode == "segment" else 1}' in status
        assert ('Partition directory:' in status) == (mode == 'segment')


# Request: Put source statistics below Style -> use the same layout in every mode.
@pytest.mark.parametrize('output_file', ['stdout', 'context.txt'])
def test_status_places_source_statistics_directly_after_style(output_file: str):
    status = ReportBuilder().build_status(
        output_file, ['first.py', 'second.py'],
        'Source files: 2 files / 1.00 KB',
        output_format='mermaid', style='simple',
    )

    assert 'Format: mermaid\nStyle: simple\nSource files: 2 files / 1.00 KB\nSource paths:' in status
    assert status.endswith('Source paths:\n  - first.py\n  - second.py\n')
