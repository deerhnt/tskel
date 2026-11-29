"""Convert tskel JSON into HTML.

    tskel --json | tskel-report
    tskel-report result.json -o source-report.html
"""
from __future__ import annotations

import argparse
import errno
import os
from os import devnull
import stat
import sys
from pathlib import Path

from .loader import InputError, JsonLoader
from .model import FormatError, Report, ReportBuilder
from .renderer import HtmlRenderer


class Cli:
    """Coordinate HTML conversion through the command line."""

    def __init__(self) -> None:
        self._loader = JsonLoader()
        self._builder = ReportBuilder()
        self._renderer = HtmlRenderer()

    def run(self, argv: list[str] | None = None) -> int:
        parser = self._build_parser()
        args = parser.parse_args(argv)
        if args.input == "-" and sys.stdin.isatty():
            parser.error("no input: give a JSON file or pipe `tskel --json` into this tool")

        try:
            report = self._builder.build(self._loader.load(args.input))
            doc = self._renderer.render(report, args.title)
        except (InputError, FormatError, OSError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

        self._print_notes(report)
        return self._write(doc, args.output)

    def _build_parser(self) -> argparse.ArgumentParser:
        p = argparse.ArgumentParser(
            prog="tskel-report",
            description="Convert tskel --json output into a single HTML report.",
            epilog="examples:\n  tskel --json | tskel-report\n"
            "  tskel-report result.json -o source-report.html",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            allow_abbrev=False,
        )
        p.add_argument("input", nargs="?", default="-", help="JSON file (default: stdin)")
        p.add_argument("-o", "--output", default="report.html",
                       help="output HTML file (default: %(default)s); use - for stdout")
        p.add_argument("--title", help="report title (default: meta.title from the JSON, if any)")
        return p

    def _print_notes(self, report: Report) -> None:
        """Write report warnings to stderr."""
        for note in report.notes:
            print(f"warning: {note}", file=sys.stderr)

    def _write(self, doc: str, output: str) -> int:
        """Write UTF-8 to the selected destination and report I/O failures."""
        data = doc.encode("utf-8", errors="replace")
        to_stdout = output == "-"
        try:
            if to_stdout:
                sys.stdout.buffer.write(data)
                sys.stdout.buffer.flush()
            else:
                Path(output).write_bytes(data)
        except OSError as exc:
            if not to_stdout or not self._is_closed_stdout_pipe(exc):
                destination = "stdout" if to_stdout else output
                print(f"error: cannot write {destination}: {exc.strerror or exc}", file=sys.stderr)
                return 1
            with open(devnull, "wb") as sink:
                os.dup2(sink.fileno(), sys.stdout.fileno())
        return 0

    def _is_closed_stdout_pipe(self, exc: OSError) -> bool:
        """Recognize the Windows CRT error for writes to a closed pipe."""
        if isinstance(exc, BrokenPipeError):
            return True
        return os.name == "nt" and exc.errno == errno.EINVAL and stat.S_ISFIFO(os.fstat(sys.stdout.fileno()).st_mode)


def main(argv: list[str] | None = None) -> int:
    return Cli().run(argv)
