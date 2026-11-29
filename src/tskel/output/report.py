import os
from collections.abc import Iterable

from ..extraction.result import ExtractionResult


class FileWriter:
    """Writes generated context documents to disk."""

    def write(self, contents: str, out_path: str) -> None:
        """Write context contents to the requested path."""
        with open(out_path, "w", encoding="utf-8", newline="\n") as file_handle:
            file_handle.write(contents)

    def write_files(self, outputs: list[tuple[str, str]]) -> None:
        """Validate all output paths, create parent directories, and write files."""
        destinations = [(os.path.abspath(path), contents) for path, contents in outputs]
        self._validate_output_paths(destinations)

        for output_path, _contents in destinations:
            parent_path = os.path.dirname(output_path)
            if parent_path:
                os.makedirs(parent_path, exist_ok=True)

        for absolute_path, contents in destinations:
            self.write(contents, absolute_path)

    def _validate_output_paths(self, outputs: list[tuple[str, str]]) -> None:
        """Validate the complete output set before any directory or file is created."""
        output_path_set = {os.path.normcase(path) for path, _contents in outputs}
        if len(output_path_set) != len(outputs):
            raise ValueError("Segment output contains colliding file paths.")
        for output_path, _contents in outputs:
            self._validate_output_path(output_path, output_path_set)

    def _validate_output_path(self, output_path: str, output_path_set: set[str]) -> None:
        """Check one file destination and every required parent directory."""
        if os.path.exists(output_path) and not os.path.isfile(output_path):
            raise ValueError(f"Segment output path '{output_path}' is not a file.")
        parent_path = os.path.dirname(output_path)
        while parent_path:
            normalized_parent = os.path.normcase(parent_path)
            if normalized_parent in output_path_set:
                raise ValueError(f"Segment output path '{normalized_parent}' conflicts with a required directory.")
            if os.path.exists(parent_path) and not os.path.isdir(parent_path):
                raise ValueError(f"Segment output directory '{parent_path}' is not a directory.")
            next_parent = os.path.dirname(parent_path)
            if next_parent == parent_path:
                break
            parent_path = next_parent


class ReportBuilder:
    """Aggregate metadata for the generated context."""

    def build(self, results: Iterable[ExtractionResult]) -> tuple[str, int, list[str], int]:
        """Aggregate a single pass without retaining the input results."""
        result_count = 0
        class_names: list[str] = []
        seen_classes: set[str] = set()
        total_size_bytes = 0

        for result_count, result in enumerate(results, start=1):
            total_size_bytes += result.size_bytes
            for class_name in result.class_names:
                if class_name not in seen_classes:
                    seen_classes.add(class_name)
                    class_names.append(class_name)

        report = f"Source files: {result_count} files / {total_size_bytes / 1024:.2f} KB"
        return report, result_count, class_names, total_size_bytes

    def build_status(
        self,
        output_file: str,
        paths: list[str],
        report: str,
        output_file_count: int = 1,
        partition_directory: str | None = None,
        output_format: str = "text",
        style: str = "auto",
    ) -> str:
        """Build the combined status retained for direct callers."""
        write_summary = None
        if output_file != "stdout":
            write_summary = self.build_write_summary(output_file, output_file_count, partition_directory)
        return CliReportFormatter().build_status(paths, report, output_format, style, write_summary=write_summary)

    def build_write_summary(
        self,
        output_file: str,
        output_file_count: int = 1,
        partition_directory: str | None = None,
    ) -> str:
        """Format destination metadata for direct callers."""
        return CliReportFormatter().build_write_summary(output_file, output_file_count, partition_directory)


class CliReportFormatter:
    """Format operation and destination summaries for CLI output."""

    def build_status(
        self, paths: list[str], report: str, output_format: str, style: str, *, write_summary: str | None = None,
    ) -> str:
        """Format source status with optional destination text for legacy callers."""
        status_lines = [
            "Completed generating the code outline.",
            "",
        ]
        if write_summary is not None:
            status_lines.append(write_summary.rstrip("\n"))
        status_lines.extend(
            [
                f"Format: {output_format}",
                f"Style: {style}",
                report,
                *self._format_source_paths(paths),
            ]
        )
        return "\n".join(status_lines) + "\n"

    def _format_source_paths(self, paths: list[str]) -> list[str]:
        """Format one input inline or several inputs as an ordered display list."""
        if len(paths) == 1:
            return [f"Source path: {self._format_input_path(paths[0])}"]
        if not paths:
            return []
        return ["Source paths:", *[f"  - {self._format_input_path(path)}" for path in paths]]

    def build_write_summary(
        self,
        output_file: str,
        output_file_count: int = 1,
        partition_directory: str | None = None,
    ) -> str:
        """Format confirmed file destinations without operational or source statistics."""
        lines = [
            f"Output file: {os.path.basename(output_file)}",
            f"Output directory: {self._format_directory_path(os.path.dirname(os.path.abspath(output_file)))}",
        ]
        if partition_directory is not None:
            lines.append(f"Partition directory: {self._format_directory_path(partition_directory)}")
        file_label = "file" if output_file_count == 1 else "files"
        lines.append(f"Output files: {output_file_count} {file_label}")
        return "\n".join(lines) + "\n"

    def _format_directory_path(self, directory: str) -> str:
        return self._format_path(directory).rstrip("/") + "/"

    def _format_input_path(self, path: str) -> str:
        display_path = self._format_path(path)
        if os.path.isdir(path) and not display_path.endswith("/"):
            display_path += "/"
        return display_path

    def _format_path(self, path: str) -> str:
        """Use an absolute path when the current directory is on another drive."""
        try:
            display_path = os.path.relpath(path, start=os.getcwd())
        except ValueError:
            display_path = os.path.abspath(path)
        return display_path.replace(os.sep, "/")
