"""Display or save generated source context using shared CLI options.

Examples:
    tskel src --lang py
    tskel src --output context.txt
"""

import argparse
from io import TextIOWrapper
import sys

from .integration.api import _generate_configured
from .arguments import CliHelpRequested, build_arg_parser as _build_arg_parser, parse_configuration
from .configuration import ConfigurationError
from .integration.extensions import OutputTransform, ExtractionTransform
from .output.report import CliReportFormatter, FileWriter
from .output.cli_output import CliOutput


def main(
    argv: list[str] | None = None,
    *,
    extraction_transform: ExtractionTransform | None = None,
    output_transform: OutputTransform | None = None,
) -> None:
    """Forward CLI options, generate once, and perform CLI output/error handling."""
    _configure_redirected_streams()
    try:
        config = parse_configuration(sys.argv[1:] if argv is None else argv)
        generation = _generate_configured(
            config,
            extraction_transform=extraction_transform,
            output_transform=output_transform,
        )
        CliOutput(CliReportFormatter(), FileWriter()).emit(config, generation)
    except CliHelpRequested as exc:
        print(exc.help_text, end="")
    except argparse.ArgumentError as exc:
        _build_arg_parser().error(str(exc))
    except (ConfigurationError, OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def _configure_redirected_streams() -> None:
    """Use UTF-8/LF for redirected CLI text without replacing caller-owned streams."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper) and not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors=stream.errors, newline="\n")


if __name__ == "__main__":
    main()
