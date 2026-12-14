"""Presentation boundary for command-line generation results."""

import os
import sys

from ..configuration import GeneratorConfig, Segment
from .generation_result import GenerationResult
from .report import CliReportFormatter, FileWriter


_LINE_COLORS = {"heading": "1;35", "container": "1;34", "callable": "32", "attribute": "33", "comment": "2"}


def _color_outline(document: str, line_kinds: dict[int, str]) -> str:
    """Apply terminal styles only to explicitly classified physical lines."""
    lines = document.splitlines(keepends=True)
    for index, kind in line_kinds.items():
        color = _LINE_COLORS.get(kind)
        if color is None or not 0 <= index < len(lines):
            continue
        content = lines[index].rstrip("\r\n")
        ending = lines[index][len(content):]
        if content:
            lines[index] = f"\x1b[{color}m{content}\x1b[0m{ending}"
    return "".join(lines)


class CliOutput:
    """Present a generation result through the requested CLI destinations."""

    def __init__(self, formatter: CliReportFormatter, file_writer: FileWriter) -> None:
        self._formatter = formatter
        self._file_writer = file_writer

    def emit(self, config: GeneratorConfig, generation: GenerationResult) -> None:
        """Finish writes, then emit one stderr message block followed by one stdout block."""
        if config.file is None:
            output = generation.document
            if config.color and config.format == "text":
                output = _color_outline(output, generation.line_kinds)
        else:
            out_path = os.path.abspath(config.file)
            partition_directory = None
            if config.segment is not Segment.NONE:
                output_root = os.path.abspath(config.segment_dir)
                output_file_count = self._write_partitions(generation, out_path, output_root)
                partition_directory = output_root if generation.partitions else None
            else:
                self._file_writer.write(generation.document, out_path)
                output_file_count = 1
            if config.quiet:
                return
            output = self._formatter.build_write_summary(out_path, output_file_count, partition_directory)

        if not config.quiet:
            status = self._formatter.build_status(
                config.paths,
                generation.report,
                output_format=config.format,
                style=config.style,
            )
            if config.file_auto_enabled:
                status = (
                    f"Automatically enabled --output {config.file} because --segment was specified.\n\n"
                    + status
                )
            print(status.rstrip("\r\n"), file=sys.stderr, end="\n\n", flush=True)
        print(output.rstrip("\r\n"), end="\n\n", flush=True)

    def _write_partitions(self, generation: GenerationResult, out_path: str, output_root: str) -> int:
        """Submit every destination together for validation before any write."""
        outputs = [(out_path, generation.document)]
        outputs.extend(
            (os.path.join(output_root, partition.relative_path), partition.document)
            for partition in generation.partitions
        )
        self._file_writer.write_files(outputs)
        return len(outputs)
