"""Verify the concrete report interface available to independent programs."""

from tskel import ExtractionResult
from tskel.output.report import ReportBuilder
import pytest


# Request: Guarantee public access -> report aggregation accepts a one-shot iterable.
def test_report_builder_consumes_single_pass_results():
    results = iter([
        ExtractionResult('first.py', [], [], False, ['Shared', 'First'], 10),
        ExtractionResult('second.py', [], [], False, ['Shared', 'Second'], 20),
    ])
    report, count, classes, size = ReportBuilder().build(results=results)

    assert report == 'Source files: 2 files / 0.03 KB'
    assert count == 2
    assert classes == ['Shared', 'First', 'Second']
    assert size == 30
    assert list(results) == []


# Request: Guarantee public access -> empty inputs retain the concrete result contract.
def test_report_builder_accepts_empty_iterator():
    assert ReportBuilder().build(iter(())) == (
        'Source files: 0 files / 0.00 KB', 0, [], 0,
    )


# Request: Written-file summaries use stdout -> expose destination-only formatting to callers.
@pytest.mark.parametrize('count', [1, 3])
def test_write_summary_formats_destinations_without_operational_status(tmp_path, monkeypatch, count):
    monkeypatch.chdir(tmp_path)
    summary = ReportBuilder().build_write_summary(
        output_file=str(tmp_path / 'index.txt'), output_file_count=count,
        partition_directory=str(tmp_path / 'parts'),
    )

    label = 'file' if count == 1 else 'files'
    assert summary == ('Output file: index.txt\nOutput directory: ./\n'
                       f'Partition directory: parts/\nOutput files: {count} {label}\n')
