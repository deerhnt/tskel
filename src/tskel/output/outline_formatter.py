"""Format per-file outline bodies for text output."""

from ..extraction.find_rules import CommentTagExtractor, FindRuleResult
from ..relation.relation_models import DisplayRelation, RelationConfigure
from .relation_formatter import RelationFormatter


class OutlineFormatter:
    """Format extracted outline lines without choosing a document envelope."""

    def format_body(
        self, struct_lines: list[str], comment_tags: list[str], find_results: list[FindRuleResult],
        relations: list[DisplayRelation], relation_settings: RelationConfigure,
        structure_spans: list[tuple[int, int, int, int]],
        line_kinds: dict[int, str] | None = None,
    ) -> list[str]:
        """Render the shared body while preserving its indentation and blank lines."""
        lines: list[str] = []

        if comment_tags:
            lines.append(f'### {CommentTagExtractor.SECTION_TITLE}\n')
            lines.extend(comment_tags)
            lines.extend(['','---', ''])

        lines.extend(self._format_rule_sections(find_results))
        structure = RelationFormatter().format(
            struct_lines, structure_spans, relations, relation_settings, line_kinds,
        )
        if line_kinds is not None:
            shifted_kinds = {index + len(lines): kind for index, kind in line_kinds.items()}
            line_kinds.clear()
            line_kinds.update(shifted_kinds)
            if comment_tags:
                line_kinds.update(dict.fromkeys(range(1, len(comment_tags) + 1), "comment"))
        lines.extend(structure if structure else ['  (no definitions found)'])
        if lines[-2:] != ["", ""]:
            lines.append('')
        return lines

    def _format_rule_sections(self, results: list[FindRuleResult]) -> list[str]:
        lines: list[str] = []
        for result in results:
            if not result.matches:
                continue
            lines.extend([f'### {result.title}', ''])
            for match in result.matches:
                if result.disable_lines:
                    lines.extend(match.text.split('\n'))
                elif '\n' in match.text:
                    lines.append(f'L{match.line_number} -')
                    lines.extend(match.text.split('\n'))
                else:
                    lines.append(f'L{match.line_number} - {match.text}')
            lines.extend(['', '---', ''])
        return lines
