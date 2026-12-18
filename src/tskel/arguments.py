"""Tree-sitter context file generator CLI.

Extracts class/function structure with type annotations from source files
and outputs a document suitable for use as LLM context.

Usage examples:
    # Display generated context on stdout, with operation status on stderr
    tskel /path/to/file.py
    tskel /path/to/src/*.js --lang js
    tskel /path/to/src --lang py
    tskel dir1 dir2 dir3

    tskel examples --json
    tskel examples --json=compact

    # Write to the format default or a chosen filename
    tskel /path/to/project --output
    tskel /path/to/project --output context.txt

    Place bare --output, --segment, --comment, --gitignore, or --match-relation
    after paths, or use -- before paths (for example, tskel -o -- src/).
    Short aliases follow the same rule.

"""

import argparse
import re
from typing import NoReturn, TextIO

from .extraction.content_filter import ContentQuery, parse_filter_query, parse_regexp_query
from .extraction.match_relation import DEFAULT_MATCH_RELATION, MatchRelationMode, parse_match_relation
from .configuration import (
    DEFAULT_JSON_LEVEL, DEFAULT_OUTPUT_FILE, JSON_LEVELS, OUTPUT_EXTENSIONS,
    CliOverrides, ConfigurationLoader, GeneratorConfig, Segment,
)
from .configuration.models import normalize_segment
from .language_handlers import STYLE_NAMES


_JSON_COMPACT_FORMAT = "json=compact"
_TRUE_VALUES = frozenset({"1", "true", "t", "yes", "y", "on"})
_FALSE_VALUES = frozenset({"0", "false", "f", "no", "n", "off"})


def _parse_bool(value: str) -> bool:
    """Parse case-insensitive CLI boolean spellings."""
    normalized = value.lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    raise argparse.ArgumentTypeError(f"invalid truth value {value!r}")


def _parse_segment(value: str) -> Segment:
    try:
        return normalize_segment(value, allow_numeric_strings=True)
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected an integer from 0 to 5 or 'file'") from error


def _parse_filter(value: str) -> ContentQuery:
    try:
        return parse_filter_query(value)
    except (ValueError, re.error) as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def _parse_regexp(value: str) -> ContentQuery:
    try:
        return parse_regexp_query(value)
    except (ValueError, re.error) as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def _parse_match_relation(value: str) -> frozenset[MatchRelationMode]:
    try:
        return parse_match_relation(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


class CliHelpRequested(Exception):
    """Carry normal CLI help to library callers without printing or exiting."""

    def __init__(self, help_text: str) -> None:
        self.help_text = help_text
        super().__init__(help_text)


class _LibraryArgumentParser(argparse.ArgumentParser):
    """Convert parser errors and help into exceptions before output is written."""

    def error(self, message: str) -> NoReturn:
        """Raise a syntax error without argparse's printing or process exit."""
        raise argparse.ArgumentError(None, message)

    def print_help(self, file: TextIO | None = None) -> NoReturn:
        """Intercept the help action before it prints to any output stream."""
        raise CliHelpRequested(self.format_help())


class ArgumentParserBuilder:
    """Own the shared CLI option schema independently of configuration loading."""

    def build(
        self,
        parser_type: type[argparse.ArgumentParser] = argparse.ArgumentParser,
    ) -> argparse.ArgumentParser:
        """Build the one shared option schema with the requested error/help boundary."""
        parser = parser_type(
            prog="tskel",
            description="Generate a structure context from source files.",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog=__doc__,
        )
        parser.add_argument(
            "paths",
            nargs="*",
            help="Source files or directories. Overrides YAML paths; defaults to ./ when neither is set.",
        )
        self._add_output_arguments(parser)
        self._add_language_arguments(parser)
        self._add_comment_arguments(parser)
        self._add_filter_arguments(parser)
        return parser

    def _add_output_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Register output arguments on the parser."""
        parser.add_argument("-q", "--quiet", action="store_true", default=None,
                            help="Suppress command messages and write summaries; keep generated output, errors, and help.")
        parser.add_argument("--color", action="store_true", default=None,
                    help="Color text outlines on stdout, including redirected output; files stay plain.")
        parser.add_argument("-f", "--format", choices=tuple(OUTPUT_EXTENSIONS), default=None,
                            help="Document syntax (default: text): " + ", ".join(OUTPUT_EXTENSIONS) + ".")
        parser.add_argument(
            "-j", "--json", dest="format", action="store_const", const=_JSON_COMPACT_FORMAT,
            help="Select compact JSON. Use --json=pretty for two-space indentation.",
        )
        parser.add_argument(
            "-j=compact", "--json=compact", dest="format", action="store_const", const=_JSON_COMPACT_FORMAT,
            help=argparse.SUPPRESS,
        )
        parser.add_argument(
            "-j=pretty", "--json=pretty", dest="format", action="store_const", const="json",
            help=argparse.SUPPRESS,
        )
        parser.add_argument(
            "-d", "--detail", dest="json_level", type=int, choices=JSON_LEVELS, metavar="LEVEL",
            help=f"JSON detail: 1-2 summary, 3-4 declaration details, 5 complete (default: {DEFAULT_JSON_LEVEL}).",
        )
        parser.add_argument("--json_level", "--json-level", type=int, choices=JSON_LEVELS, help=argparse.SUPPRESS)
        parser.add_argument(
            "-o", "--output", dest="file",
            metavar="FILE",
            nargs="?",
            const="",
            help=(f"Write output to FILE. Bare --output or --output 1 uses the format default "
                  f"({DEFAULT_OUTPUT_FILE} for text); the value true also selects it. "
                  "Other values are filenames."),
        )
        parser.add_argument("--file", nargs="?", const="", help=argparse.SUPPRESS)
        parser.add_argument(
            "-s", "--segment",
            nargs="?",
            const=Segment.DEPTH_1,
            type=_parse_segment,
            metavar="N|file",
            help=("Split output by maximum directory depth (0-5; bare selects 1) or by source file. "
                  "Enables default file output if needed."),
        )

    def _add_language_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Register language arguments on the parser."""
        parser.add_argument("-S", "--style", choices=STYLE_NAMES, default=None,
                            help="Signature language style; auto follows the selected parser for each file.")
        parser.add_argument(
            "-l", "--lang", metavar="LANG", help="Activate only the handler for the given language extension (e.g. py, js, php)."
        )
        parser.add_argument(
            "-P", "--public-only",
            dest="public_only",
            action="store_true",
            default=None,
            help="Emit only public class methods and constructors (default: false).",
        )
        parser.add_argument("--public_only", action="store_true", default=None, help=argparse.SUPPRESS)

    def _add_comment_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Register comment arguments on the parser."""
        parser.add_argument(
            "-C", "--comment",
            dest="enable_comment",
            nargs="?",
            const=True,
            type=_parse_bool,
            metavar="BOOL",
            default=None,
            help="Include documentation comments (default: true).",
        )
        parser.add_argument(
            "--comment-scope",
            action="append",
            metavar="SCOPE",
            default=None,
            help="Documentation-comment scope: global, class, method, or all. Can be repeated.",
        )
        parser.add_argument("--comment_scope", action="append", help=argparse.SUPPRESS)

    def _add_filter_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Register filter arguments on the parser."""
        parser.add_argument(
            "-g", "--gitignore",
            nargs="?",
            const=True,
            type=_parse_bool,
            metavar="BOOL",
            default=None,
            help="Apply root and nested .gitignore filtering during directory traversal (default: true).",
        )
        parser.add_argument("-c", "--config", metavar="FILE", help="Load settings from a YAML or JSON configuration file.")
        parser.add_argument(
            "-x", "--exclude",
            metavar="PATTERN",
            action="append",
            dest="excludes",
            help='Regex pattern to exclude files/dirs by path. Can be specified multiple times. e.g. "abc", "(abc1|abc2)"',
        )
        parser.add_argument(
            "-i", "--include",
            metavar="PATTERN",
            action="append",
            dest="globs",
            help="Include relative paths matching a quoted wildcard before exclusions. Repeat for OR; * matches /.",
        )
        parser.add_argument(
            "-m", "--match",
            metavar="TEXT|/REGEX/[i]",
            action="append",
            dest="content_filters",
            type=_parse_filter,
            help="Keep files whose class/method/global-function names or comments match text or /regex/.",
        )
        parser.add_argument(
            "--match-relation",
            dest="match_relation",
            nargs="?",
            const=DEFAULT_MATCH_RELATION,
            type=_parse_match_relation,
            default=None,
            metavar="callee|caller|all",
            help="Expand --match files by 1-hop class relations: callee, caller, or all (bare defaults to all).",
        )
        parser.add_argument("--glob", dest="globs", action="append", help=argparse.SUPPRESS)
        parser.add_argument("--filter", dest="content_filters", action="append", type=_parse_filter,
                            help=argparse.SUPPRESS)
        parser.add_argument(
            "--regexp",
            "-e",
            metavar="REGEX",
            action="append",
            dest="content_regexps",
            type=_parse_regexp,
            help=argparse.SUPPRESS,
        )


def build_arg_parser(
    parser_type: type[argparse.ArgumentParser] = argparse.ArgumentParser,
) -> argparse.ArgumentParser:
    """Build the shared CLI schema with the requested error/help boundary."""
    return ArgumentParserBuilder().build(parser_type)


def parse_configuration(args: list[str]) -> GeneratorConfig:
    """Load CLI/YAML settings without source reads, output, or process exit.

    Invalid option syntax raises argparse.ArgumentError. Help raises
    CliHelpRequested before configuration discovery or source processing.
    """
    if not isinstance(args, list) or any(not isinstance(value, str) for value in args):
        raise TypeError("args must be a list of strings without the executable name.")
    namespace = build_arg_parser(_LibraryArgumentParser).parse_args(args)
    return _load_configuration(namespace)


def _load_configuration(args: argparse.Namespace) -> GeneratorConfig:
    """Load YAML settings with explicit parsed CLI overrides."""
    json_compact = args.format == _JSON_COMPACT_FORMAT
    return ConfigurationLoader().load(
        CliOverrides(
            format="json" if json_compact else args.format,
            json_compact=json_compact,
            json_level=args.json_level,
            style=args.style,
            config=args.config,
            paths=args.paths or None,
            file=args.file,
            segment=args.segment,
            enable_comment=args.enable_comment,
            comment_scope=args.comment_scope,
            excludes=args.excludes,
            globs=args.globs,
            content_filters=tuple((args.content_filters or []) + (args.content_regexps or [])),
            match_relation=args.match_relation,
            disable_gitignore=None if args.gitignore is None else not args.gitignore,
            lang=args.lang,
            public_only=args.public_only,
            quiet=args.quiet,
            color=args.color,
        )
    )


