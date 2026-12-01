"""Assemble text outlines and directory partition indexes."""

from collections.abc import Iterator
import os

from ..configuration import Segment
from ..extraction.find_rules import FindRuleResult
from ..extraction.result import ExtractionResult
from ..relation.relation_models import DisplayRelation, RelationConfigure
from ..relation.relation_resolver import RelationResolver
from .output_renderer import OutputRenderer, _partition_relative_path, _resolve_outline_relations
from ..output.outline_formatter import OutlineFormatter
from ..output.generation_result import PartitionDocument


class TextOutputRenderer(OutputRenderer):
    """Assemble text documents through the supplied outline formatter."""

    MAX_CLASS_NAMES_PER_LINE = 5

    def __init__(self, outline_formatter: OutlineFormatter, resolver: RelationResolver, settings: RelationConfigure,
                 *, title: str | None = None) -> None:
        """Retain the supplied text presentation and association collaborators."""
        self._outline_formatter = outline_formatter
        self._resolver = resolver
        self._settings = settings
        self._title = title

    def render(
        self, extracted: list[tuple[ExtractionResult, str]], segment: Segment, partition_prefix: str,
        *, line_kinds: dict[int, str] | None = None,
    ) -> tuple[str, list[PartitionDocument]]:
        """Render the complete outline or its populated partitions."""
        relations = _resolve_outline_relations(extracted, self._resolver, self._settings)
        blocks = self._iter_file_blocks(extracted, relations, line_kinds if segment is Segment.NONE else None)
        if segment is Segment.NONE:
            document = self.format_document([block for _result, block, _path in blocks])
            if self._title is not None and line_kinds is not None:
                shifted = {index + self._title.count("\n") + 2: kind for index, kind in line_kinds.items()}
                line_kinds.clear()
                line_kinds.update(shifted)
            return self._with_title(document), []
        grouped: dict[str, list[tuple[ExtractionResult, list[str]]]] = {}
        for result, block, path in blocks:
            grouped.setdefault(_partition_relative_path(path, segment, ".txt"), []).append((result, block))
        partitions = [
            PartitionDocument(
                relative_path=path,
                document=self._with_title(self.format_document([block for _result, block in files])),
                class_names=[name for result, _block in files for name in result.class_names],
            )
            for path, files in sorted(grouped.items())
        ]
        document_prefix = self.format_document([])
        index = self.format_partition_index(
            [(partition.relative_path, partition.class_names) for partition in partitions],
            path_prefix=partition_prefix,
        )
        return self._with_title(f"{document_prefix}\n\n{index}"), partitions

    def _with_title(self, document: str) -> str:
        """Prepend the configured heading to a generated text document."""
        if self._title is None:
            return document
        return f"# {self._title}\n\n{document}"

    def render_with_metadata(
        self, extracted: list[tuple[ExtractionResult, str]], segment: Segment, partition_prefix: str,
    ) -> tuple[str, list[PartitionDocument], dict[int, str]]:
        """Collect line categories through the same injectable rendering operation."""
        line_kinds: dict[int, str] = {}
        document, partitions = self.render(extracted, segment, partition_prefix, line_kinds=line_kinds)
        return document, partitions, line_kinds

    def _iter_file_blocks(
        self, extracted: list[tuple[ExtractionResult, str]], relations: dict[str, list[DisplayRelation]],
        line_kinds: dict[int, str] | None = None,
    ) -> Iterator[tuple[ExtractionResult, list[str], str]]:
        """Format each source block using its prepared relation associations."""
        line_offset = 0
        for result, path in extracted:
            block_kinds = dict(result.structure_line_kinds)
            block = self.format_file_block(
                path, result.structure_lines, result.comment_tags, result.is_entry, result.find_results,
                relations=relations.get(path.replace(os.sep, "/"), []),
                relation_settings=self._settings, structure_spans=result.structure_spans,
                line_kinds=block_kinds,
            )
            if line_kinds is not None:
                line_kinds.update({line_offset + index: kind for index, kind in block_kinds.items()})
            line_offset += sum(line.count("\n") + 1 for line in block)
            yield result, block, path

    def format_file_block(
        self,
        rel_path: str,
        struct_lines: list[str],
        comment_tags: list[str],
        is_entry: bool,
        find_results: list[FindRuleResult] | None = None,
        relations: list[DisplayRelation] | None = None,
        relation_settings: RelationConfigure | None = None,
        structure_spans: list[tuple[int, int, int, int]] | None = None,
        line_kinds: dict[int, str] | None = None,
    ) -> list[str]:
        """Build the Tree-sitter context lines for one source file.

        Args:
            rel_path:     Relative path shown in the section header.
            struct_lines: Class/function structure lines from AstWalker.
            comment_tags: Annotation lines from CommentTagExtractor.
            is_entry:     Whether the file defines a main entry point.

        Returns:
            List of Tree-sitter context lines (not joined) for easy concatenation.
        """
        entry_tag = ' [entry]' if is_entry else ''
        body = self._outline_formatter.format_body(
            struct_lines, comment_tags, find_results or [], relations or [],
            relation_settings or RelationConfigure(), structure_spans or [], line_kinds,
        )
        if line_kinds is not None:
            physical_kinds: dict[int, str] = {0: "heading"}
            position = 2
            for index, line in enumerate(body):
                width = line.count("\n") + 1
                if index in line_kinds:
                    physical_kinds.update({position + offset: line_kinds[index] for offset in range(width)})
                position += width
            line_kinds.clear()
            line_kinds.update(physical_kinds)
        display_path = rel_path.replace(os.sep, "/")
        return [f"## {display_path}{entry_tag}", '', *body]

    def format_document(self, file_blocks: list[list[str]]) -> str:
        """Join formatted source-file blocks into a document."""
        all_lines: list[str] = []

        for block in file_blocks:
            all_lines.extend(block)

        return '\n'.join(all_lines)

    def format_partition_index(
        self,
        partitions: list[tuple[str, list[str]]],
        path_prefix: str = "",
    ) -> str:
        """Render links to partition documents, grouped by their parent directory."""
        lines = ["### Directory Index", ""]
        current_parent: str | None = None
        normalized_prefix = path_prefix.replace(os.sep, "/").rstrip("/")
        for relative_path, class_names in sorted(partitions):
            normalized_path = relative_path.replace(os.sep, "/")
            link_path = "/".join(part for part in (normalized_prefix, normalized_path) if part)
            parent_path, _separator, file_name = link_path.rpartition("/")
            if current_parent is not None:
                lines.append("")
            if parent_path != current_parent:
                if parent_path:
                    lines.extend([f"{parent_path}/", ""])
                current_parent = parent_path
            lines.append(f"- [{file_name}]({link_path})")
            lines.extend(self._format_class_names(class_names))
        return "\n".join(lines)

    def _format_class_names(self, class_names: list[str]) -> list[str]:
        """Wrap class names while preserving commas between continued lines."""
        lines: list[str] = []
        for start in range(0, len(class_names), self.MAX_CLASS_NAMES_PER_LINE):
            end = start + self.MAX_CLASS_NAMES_PER_LINE
            suffix = "," if end < len(class_names) else ""
            lines.append(f"  {', '.join(class_names[start:end])}{suffix}")
        return lines
