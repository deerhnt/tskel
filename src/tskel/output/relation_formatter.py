"""Place selected relation evidence within formatted source declarations."""

from ..relation.relation_models import DisplayRelation, RelationConfigure


class RelationFormatter:
    """Render relation placements without retaining per-document state."""

    def format(
        self, structure: list[str], spans: list[tuple[int, int, int, int]],
        relations: list[DisplayRelation], settings: RelationConfigure,
        line_kinds: dict[int, str] | None = None,
    ) -> list[str]:
        """Merge selected syntax events into their source declarations using byte ranges."""
        if not settings.enable:
            return structure
        before: list[str] = []
        after: list[str] = []
        insertions: dict[int, list[str]] = {}
        incoming: list[DisplayRelation] = []
        for relation in self._visible_relations(relations, settings):
            if relation.kind == "import":
                self._append_import(relation, before)
                continue
            if relation.incoming:
                incoming.append(relation)
                continue
            self._place_outgoing_relation(relation, structure, spans, after, insertions)
        footers = self._format_incoming_sections(incoming, structure, spans)
        return self._merge_relation_lines(structure, before, after, insertions, footers, line_kinds)

    def _append_import(self, relation: DisplayRelation, before: list[str]) -> None:
        """Append each original import statement once before the declarations."""
        statement = relation.expression or f"import {relation.target}"
        if statement not in before:
            before.append(statement)

    def _place_outgoing_relation(
        self, relation: DisplayRelation, structure: list[str],
        spans: list[tuple[int, int, int, int]], after: list[str],
        insertions: dict[int, list[str]],
    ) -> None:
        """Place an event at its source declaration, keeping calls one space from the margin."""
        anchor = self._relation_anchor(relation, spans)
        text = self._outgoing_text(relation, anchor, structure)
        is_call = relation.kind in {"call_instance", "call_static"}
        if anchor is None:
            after.append((" " if is_call else "") + text)
            return
        index, _indent = anchor
        header = structure[index]
        width = 1 if is_call else len(header) - len(header.lstrip()) + 1
        insertions.setdefault(index, []).append(" " * width + text)

    def _visible_relations(self, relations: list[DisplayRelation], settings: RelationConfigure) -> list[DisplayRelation]:
        """Select visible events once per source span, preserving source order."""
        selected: list[DisplayRelation] = []
        seen: set[tuple[bool, str, int, str]] = set()
        for relation in relations:
            if not self._relation_is_visible(relation, settings):
                continue
            identity = (relation.incoming, relation.source_file, relation.start_byte, relation.expression or relation.target)
            if identity not in seen:
                seen.add(identity)
                selected.append(relation)
        return selected

    def _outgoing_text(
        self, relation: DisplayRelation, anchor: tuple[int, int] | None, structure: list[str],
    ) -> str:
        """Keep hidden-method events identified when their visible anchor is a container."""
        if anchor is not None:
            header = structure[anchor[0]].lstrip().removeprefix("export ")
            if header.startswith(("class ", "struct ", "interface ", "enum ")):
                container = header.split(" ", 1)[1].split("(", 1)[0].split()[0].rstrip(":")
                if relation.source.rsplit(".", 1)[-1] != container:
                    return f"{relation.source}: {relation.expression}"
        return relation.expression

    def _merge_relation_lines(
        self, structure: list[str], before: list[str], after: list[str],
        insertions: dict[int, list[str]], footers: dict[int, list[str]],
        line_kinds: dict[int, str] | None = None,
    ) -> list[str]:
        """Assemble declaration lines with their prepared inline events and caller sections."""
        lines = before + ([""] if before and structure else [])
        shifted_kinds: dict[int, str] = {}
        for index, line in enumerate(structure):
            if line_kinds is not None and index in line_kinds:
                shifted_kinds[len(lines)] = line_kinds[index]
            lines.append(line)
            lines.extend(insertions.get(index, []))
            lines.extend(footers.get(index, []))
        if after:
            if lines and lines[-1]:
                lines.append("")
            lines.extend(after)
        if line_kinds is not None:
            line_kinds.clear()
            line_kinds.update(shifted_kinds)
        return lines

    def _relation_anchor(
        self, relation: DisplayRelation, spans: list[tuple[int, int, int, int]],
    ) -> tuple[int, int] | None:
        """Locate the narrowest visible declaration enclosing an event."""
        if relation.incoming:
            return next(((index, indent) for start, _end, index, indent in spans
                         if start == relation.target_start_byte), None)
        candidates = [span for span in spans if span[0] <= relation.start_byte < span[1]]
        if not candidates:
            return None
        _start, _end, index, indent = min(candidates, key=lambda span: span[1] - span[0])
        return index, indent

    def _format_incoming_sections(
        self, relations: list[DisplayRelation], structure: list[str],
        spans: list[tuple[int, int, int, int]],
    ) -> dict[int, list[str]]:
        """Group selected callers into a compact subsection after their target class members."""
        groups: dict[tuple[int, int], list[DisplayRelation]] = {}
        for relation in relations:
            anchor = self._relation_anchor(relation, spans)
            if anchor is not None:
                groups.setdefault(anchor, []).append(relation)
        footers: dict[int, list[str]] = {}
        for (index, indent), callers in sorted(groups.items(), reverse=True):
            end = self._class_last_line(structure, index, indent)
            class_name = callers[0].target.partition("::")[2].rsplit(".", 1)[-1]
            lines = ["", f"[{class_name} References]"]
            lines.extend(self._format_references(callers))
            footers.setdefault(end, []).extend(lines)
        return footers

    def _class_last_line(self, structure: list[str], index: int, indent: int) -> int:
        """Find the last nonblank line within a rendered class, including nested members."""
        end = index
        for position in range(index + 1, len(structure)):
            line = structure[position]
            if not line.strip():
                continue
            if len(line) - len(line.lstrip()) <= indent * 2:
                break
            end = position
        return end

    def _format_references(self, relations: list[DisplayRelation]) -> list[str]:
        """Group unique caller scopes by file without source line numbers."""
        files: dict[str, set[str]] = {}
        for relation in relations:
            files.setdefault(relation.source_file, set()).add(relation.source)
        lines: list[str] = []
        for path, scopes in sorted(files.items()):
            callers = sorted(scope for scope in scopes if scope != "<module>")
            lines.append(path + (": " + ", ".join(callers) if callers else ""))
        return lines

    def _relation_is_visible(self, relation: DisplayRelation, settings: RelationConfigure) -> bool:
        if relation.kind == "import":
            return settings.include_import
        if not relation.incoming and relation.kind == "references":
            return False
        return relation.kind in settings.class_kinds
