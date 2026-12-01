"""Serialize detached source declarations and selected relations as JSON."""

from collections import Counter
import json
import os

from ..configuration import DEFAULT_JSON_LEVEL, Segment, validate_json_level
from ..extraction.result import ExtractionResult
from ..output.generation_result import PartitionDocument
from ..relation.relation_models import DisplayRelation, RelationConfigure
from ..relation.relation_resolver import RelationResolver
from ..models import ClassDeclaration, MemberDeclaration, ParameterDeclaration
from .output_renderer import OutputRenderer


class JsonOutputRenderer(OutputRenderer):
    """Map source analysis records to version 2 of the JSON document."""

    def __init__(
        self, resolver: RelationResolver, settings: RelationConfigure, *,
        compact: bool = False, level: int = DEFAULT_JSON_LEVEL, title: str | None = None,
    ) -> None:
        self._resolver = resolver
        self._settings = settings
        self._compact = compact
        self._title = title
        level = validate_json_level(level)
        self._include_structure = level >= 3
        self._include_evidence = level == DEFAULT_JSON_LEVEL

    @property
    def requires_structure(self) -> bool:
        return True

    def validate_segment(self, segment: Segment) -> None:
        """Reject segmented JSON before source I/O."""
        super().validate_segment(segment)
        if segment is not Segment.NONE:
            raise ValueError("JSON output does not support segmented output.")

    def render(
        self, extracted: list[tuple[ExtractionResult, str]], segment: Segment, partition_prefix: str,
    ) -> tuple[str, list[PartitionDocument]]:
        """Serialize the selected files and their resolved relations."""
        files = [self._file(result, path.replace(os.sep, "/")) for result, path in extracted]
        payload = {"schema_version": 2, "files": files}
        if self._title is not None:
            payload["meta"] = {"title": self._title}
        if self._include_evidence:
            payload["relations"] = self._relations(extracted)
        indent = None if self._compact else 2
        separators = (",", ":") if self._compact else None
        return json.dumps(payload, ensure_ascii=False, indent=indent, separators=separators) + "\n", []

    def _file(self, result: ExtractionResult, path: str) -> dict:
        structure = result.structure
        declarations = [(item.start_byte, self._container(item))
                        for item in (*structure.classes, *structure.source_containers)]
        declarations.extend((item.start_byte, self._member(item))
                            for item in (*structure.functions, *structure.attributes))
        fields = {
            "path": path,
            "language": structure.language or None,
            "is_entry": result.is_entry,
            "class_names": result.class_names,
            "declarations": [item for _, item in sorted(declarations, key=self._position)],
        }
        if self._include_evidence:
            fields.update(self._file_evidence(result))
        return fields

    def _file_evidence(self, result: ExtractionResult) -> dict:
        """Collect file-wide comments, exported symbols, and search results."""
        structure = result.structure
        return {
            "comments": structure.file_documentation if structure.file_documentation is not None else structure.documentation,
            "comment_tags": self._tags(result),
            "exports": [
                {"name": fact.target, "binding": fact.binding or None, "module": fact.module or None,
                 "line": fact.line, "start_byte": fact.start_byte}
                for fact in structure.symbols if fact.kind == "export"
            ],
            "find_results": [
                {"id": rule.id, "title": rule.title,
                 "matches": [{"line": match.line_number, "text": match.text} for match in rule.matches]}
                for rule in result.find_results if rule.matches
            ],
        }

    def _tags(self, result: ExtractionResult) -> list[dict[str, str | int]]:
        """Respect legacy extraction transforms that remove displayed tags."""
        available = Counter(result.comment_tags)
        tags = []
        for match in result.comment_tag_matches:
            if available[match.display]:
                tags.append({"tag": match.tag, "text": match.text, "line": match.line})
                available[match.display] -= 1
        return tags

    def _position(self, declaration: tuple[int | None, dict]) -> int:
        return declaration[0] if declaration[0] is not None else -1

    def _container(self, declaration: ClassDeclaration) -> dict:
        fields = {
            "kind": declaration.kind or "unknown",
            "name": declaration.name,
            "qualified_name": declaration.qualified_name,
        }
        if not self._include_structure:
            return fields

        fields.update(
            visibility=declaration.visibility or None,
            modifiers=declaration.modifiers,
            bases=declaration.bases,
            interfaces=declaration.interfaces,
            is_abstract=declaration.is_abstract,
            members=[self._member(member, declaration.qualified_name) for member in sorted(
                declaration.members,
                key=lambda item: item.start_byte if item.start_byte is not None else -1,
            )],
        )
        if self._include_evidence:
            fields.update(self._declaration_evidence(
                declaration.documentation, declaration.start_byte, declaration.end_byte, declaration.source, declaration.line,
            ))
        return fields

    def _member(self, member: MemberDeclaration, owner: str = "") -> dict:
        fields = {
            "kind": self._member_kind(member),
            "name": member.name,
            "qualified_name": f"{owner}.{member.name}" if owner else member.name,
        }
        if not self._include_structure:
            return fields

        fields.update(visibility=member.visibility or None, modifiers=member.modifiers)
        if self._include_evidence:
            fields.update(self._declaration_evidence(
                member.documentation or member.global_documentation, member.start_byte, member.end_byte, member.source,
                member.line,
            ))
        if member.is_attribute and not member.is_method:
            fields["type"] = member.type_name or None
        else:
            fields.update(
                return_type=member.type_name or None,
                declaration_keyword=member.declaration_keyword or None,
                parameters=[
                    self._parameter(parameter)
                    for parameter in (member.source_parameters or member.parameter_declarations)
                ],
            )
        return fields

    def _parameter(self, parameter: ParameterDeclaration) -> dict:
        fields = {
            "name": parameter.name or None,
            "type": parameter.type_name or None,
            "default": parameter.default_value or None,
            "is_receiver": parameter.is_receiver,
        }
        if self._include_evidence:
            fields["source"] = parameter.source or None
        return fields

    def _declaration_evidence(
        self, comments: tuple[str, ...], start: int | None, end: int | None, source: str, line: int | None,
    ) -> dict:
        return {"comments": comments, "span": self._span(start, end), "source": source or None, "line": line}

    def _member_kind(self, member: MemberDeclaration) -> str:
        if member.is_constructor:
            return "constructor"
        if member.is_constant:
            return "constant"
        if member.is_attribute:
            return "property" if "property" in member.modifiers else "attribute"
        return "method" if member.is_method else "function"

    def _span(self, start: int | None, end: int | None) -> dict[str, int] | None:
        if start is None or end is None:
            return None
        return {"start_byte": start, "end_byte": end}

    def _relations(self, extracted: list[tuple[ExtractionResult, str]]) -> list[dict]:
        """Preserve outgoing event evidence before diagram edge deduplication."""
        if not self._settings.enable and not any(
            item.bases for result, _ in extracted for item in result.structure.classes
        ):
            return []
        starts = {
            (path.replace(os.sep, "/"), item.qualified_name): item.start_byte
            for result, path in extracted for item in result.structure.classes
        }
        owners = {
            (path.replace(os.sep, "/"), item.start_byte): item.qualified_name
            for result, path in extracted for item in result.structure.classes
        }
        spans = self._source_spans(extracted)
        relations = []
        for events in self._resolver.resolve_structure(extracted, self._settings).values():
            for event in events:
                relation = self._relation(event, starts, owners, spans)
                if relation is not None:
                    relations.append(relation)
        return relations

    def _source_spans(
        self, extracted: list[tuple[ExtractionResult, str]],
    ) -> dict[tuple[str, str], list[tuple[int, int]]]:
        """Index declaration spans so same-name source scopes can be distinguished."""
        spans: dict[tuple[str, str], list[tuple[int, int]]] = {}
        for result, raw_path in extracted:
            path = raw_path.replace(os.sep, "/")
            for item in (*result.structure.classes, *result.structure.source_containers):
                spans.setdefault((path, item.qualified_name), []).append((item.start_byte, item.end_byte))
                for member in item.members:
                    if member.start_byte is not None and member.end_byte is not None:
                        name = f"{item.qualified_name}.{member.name}"
                        spans.setdefault((path, name), []).append((member.start_byte, member.end_byte))
            for item in result.structure.functions:
                if item.start_byte is not None and item.end_byte is not None:
                    spans.setdefault((path, item.name), []).append((item.start_byte, item.end_byte))
        return spans

    def _relation(
        self, event: DisplayRelation, starts: dict[tuple[str, str], int],
        owners: dict[tuple[str, int], str],
        spans: dict[tuple[str, str], list[tuple[int, int]]],
    ) -> dict | None:
        target_path, separator, target_name = event.target.partition("::")
        if not separator:
            target_path = ""
        kind = event.kind
        if event.incoming or kind == "export":
            return None
        if kind == "import":
            if not self._settings.include_import:
                return None
            target_path, target_name = event.target_file, ""
        elif kind == "inheritance":
            if not separator:
                return None
        elif kind not in self._settings.class_kinds:
            return None
        if kind == "inheritance":
            source_name = owners.get((event.source_file, event.start_byte))
            source_start = event.start_byte
        else:
            source_name = event.source if event.source != "<module>" else None
            candidates = spans.get((event.source_file, event.source), [])
            source_start = next((start for start, end in candidates if start <= event.start_byte < end), None)
        fields = {
            "kind": kind,
            "source": {"path": event.source_file, "qualified_name": source_name,
                       "start_byte": source_start},
            "target": {"path": target_path or None,
                       "qualified_name": target_name or None,
                       "start_byte": starts.get((target_path, target_name)) if target_name else None},
            "line": event.line or None,
            "start_byte": event.start_byte,
            "expression": (event.expression if kind == "import" else event.source_expression) or None,
        }
        if kind == "import":
            fields.update(module=event.module or None, target_name=event.target_name or None, binding=event.via or None)
        elif not separator:
            fields["target_name"] = event.target_name or None
        return fields
