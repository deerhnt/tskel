"""Customize aggregate report text through the existing report_builder injection.

Examples:
    python examples/extends/output/custom_report.py
    python -m examples.extends.output.custom_report
"""

from collections.abc import Iterable
from pathlib import Path

from tskel import ExtractionResult, create_generator
from tskel.output.report import ReportBuilder


class ApplicationReportBuilder(ReportBuilder):
    """Add an application heading while retaining standard aggregate metadata."""

    def build(self, results: Iterable[ExtractionResult]) -> tuple[str, int, list[str], int]:
        """Consume results once through standard aggregation and customize its text."""
        report, count, class_names, total_size_bytes = super().build(results)
        return 'Application report\n' + report, count, class_names, total_size_bytes


def main() -> None:
    """Generate the sample context and display only its customized report."""
    path = Path(__file__).resolve().parents[3] / 'examples/basic/sample.py'
    generator = create_generator(report_builder=ApplicationReportBuilder())
    result = generator.generate_with_report([str(path)])
    print(result.report)


if __name__ == '__main__':
    main()
