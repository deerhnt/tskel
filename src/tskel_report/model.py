"""Validate tskel JSON and normalize it into a stable internal schema.

All tolerance for format drift lives here, so the HTML front end only ever
sees the normalized schema.

Tolerated (never an error): unknown keys, missing optional keys, null values,
unknown declaration kinds, odd value types, any json_level (1-5).
Fatal (FormatError): no "files" array, or files that are mostly not shaped
like files at all.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypedDict

JsonObject = dict[str, object]

EXPECTED_SCHEMA_VERSION = 2

_CONTAINER_KINDS = {
    "class", "interface", "struct", "enum", "trait", "module", "namespace", "protocol",
    "object", "record", "union", "impl", "mixin", "extension", "package",
}
_CALLABLE_KINDS = {
    "function", "method", "constructor", "destructor", "operator", "lambda", "accessor",
    "getter", "setter", "initializer", "closure",
}
_ATTRIBUTE_KINDS = {
    "constant", "const", "field", "attribute", "property", "variable", "enum_member", "enumerator",
}
# Fields that only exist from a given json_level on (see tskel json.md, "Detail levels").
_LEVEL5_FILE_KEYS = ("comments", "comment_tags", "find_results", "exports")
_LEVEL5_DECL_KEYS = ("comments", "source", "span")
_LEVEL34_DECL_KEYS = ("visibility", "modifiers", "members", "parameters", "bases", "interfaces")


class FormatError(Exception):
    """The JSON differs too much from the expected tskel format."""


class FileView(TypedDict):
    id: int
    path: str
    language: str
    entry: bool
    classNames: list[str]
    comments: list[str]


class DeclView(TypedDict):
    """A declaration or member (one row of the Declarations tab)."""

    id: int
    path: str
    language: str
    kind: str
    cat: str  # container, callable, attribute, or other
    name: str  # qualified name when available
    owner: str  # qualified name of the owning container, "" at file level
    depth: int
    visibility: str
    modifiers: list[str]
    abstract: bool
    bases: list[str]
    interfaces: list[str]
    signature: str
    members: int | None
    comments: list[str]
    source: str
    start: int | None
    end: int | None
    line: int | None
    text: str


class FindView(TypedDict):
    id: int
    path: str
    language: str
    kind: str  # rule id
    name: str  # rule title (falls back to the id)
    line: int | None
    text: str


class TagView(TypedDict):
    id: int
    path: str
    language: str
    kind: str  # tag
    name: str
    line: int | None
    text: str


class ExportView(TypedDict):
    id: int
    path: str
    language: str
    kind: str
    name: str
    binding: str
    module: str
    line: int | None
    text: str


class RelationView(TypedDict):
    id: int
    path: str  # source file
    language: str
    kind: str
    name: str  # source: qualified name, or the file path when unknown
    target: str
    module: str
    binding: str
    line: int | None
    expr: str
    text: str


class ReportItems(TypedDict):
    """Keep each tab's rows in its own typed list."""

    decl: list[DeclView]
    find: list[FindView]
    tag: list[TagView]
    export: list[ExportView]
    relation: list[RelationView]


@dataclass
class Report:
    """Normalized report ready for HTML rendering."""

    schema_version: int | None
    level: str  # "1-2" | "3-4" | "5": inferred from the fields present
    files: list[FileView]
    items: ReportItems
    notes: list[str] = field(default_factory=list)
    title_hint: str = ""


@dataclass
class _FileContext:
    """Per-file state while walking declarations."""

    path: str
    language: str
    rows: list[DeclView] = field(default_factory=list)
    seen: set[tuple[str, str, int | None, int | None, bool]] = field(default_factory=set)
    depths: dict[str, int] = field(default_factory=dict)
    keys: set[str] = field(default_factory=set)
    skipped: int = 0


class ReportBuilder:
    """Builds a Report from parsed tskel JSON."""

    def build(self, data: JsonObject) -> Report:
        raw = self._files_array(data)
        entries, notes = self._object_entries(raw)
        self._require_file_shape(entries)

        files: list[FileView] = []
        items: ReportItems = {"decl": [], "find": [], "tag": [], "export": [], "relation": []}
        decl_keys: set[str] = set()
        skipped = 0
        for raw_file in entries:
            view = self._file_view(raw_file, len(files))
            files.append(view)
            ctx = self._walk_declarations(raw_file, view, len(items["decl"]))
            items["decl"] += ctx.rows
            decl_keys |= ctx.keys
            skipped += ctx.skipped
            items["find"] += self._find_rows(raw_file, view, len(items["find"]))
            items["tag"] += self._tag_rows(raw_file, view, len(items["tag"]))
            items["export"] += self._export_rows(raw_file, view, len(items["export"]))
        items["relation"] = self._relation_rows(data.get("relations"), files)

        if skipped:
            notes.append(f"skipped {skipped} non-object declarations")
        notes += self._consistency_notes(data, entries)
        meta = self._dict(data.get("meta"))
        return Report(
            schema_version=self._int(data.get("schema_version")),
            level=self._infer_level(data, entries, decl_keys),
            files=files,
            items=items,
            notes=notes,
            title_hint=self._optional_text(meta.get("title")),
        )

    # --- validation -------------------------------------------------------

    def _files_array(self, data: JsonObject) -> list[object]:
        raw = data.get("files")
        if not isinstance(raw, list):
            raise FormatError('missing "files" array: not tskel --json output?')
        return raw

    def _object_entries(self, raw: list[object]) -> tuple[list[JsonObject], list[str]]:
        entries = [r for r in raw if isinstance(r, dict)]
        if raw and len(entries) * 2 < len(raw):
            raise FormatError('"files" entries are not objects')
        notes = []
        if len(entries) < len(raw):
            notes.append(f"skipped {len(raw) - len(entries)} non-object entries in files")
        return entries, notes

    def _require_file_shape(self, entries: list[JsonObject]) -> None:
        informative = sum(1 for e in entries if "path" in e or "declarations" in e)
        if entries and informative * 2 < len(entries):
            raise FormatError('most files have neither "path" nor "declarations"')

    def _consistency_notes(self, data: JsonObject, entries: list[JsonObject]) -> list[str]:
        notes = []
        version = self._int(data.get("schema_version"))
        if version != EXPECTED_SCHEMA_VERSION:
            shown = "missing" if data.get("schema_version") is None else repr(data.get("schema_version"))
            notes.append(f"schema_version is {shown} (expected {EXPECTED_SCHEMA_VERSION}); fields may differ")
        no_path = sum(1 for e in entries if not self._str(e.get("path")))
        if no_path:
            notes.append(f"{no_path} files have no path")
        return notes

    def _infer_level(self, data: JsonObject, entries: list[JsonObject], decl_keys: set[str]) -> str:
        """json_level is not part of the document, so it is inferred from the fields present."""
        if "relations" in data or any(k in e for e in entries for k in _LEVEL5_FILE_KEYS):
            return "5"
        if any(k in decl_keys for k in _LEVEL5_DECL_KEYS):
            return "5"
        if any(k in decl_keys for k in _LEVEL34_DECL_KEYS):
            return "3-4"
        return "1-2"

    # --- files ------------------------------------------------------------

    def _file_view(self, raw: JsonObject, idx: int) -> FileView:
        return {
            "id": idx,
            "path": self._str(raw.get("path")),
            "language": self._str(raw.get("language")),
            "entry": raw.get("is_entry") is True,
            "classNames": self._text_list(raw.get("class_names")),
            "comments": self._text_list(raw.get("comments")),
        }

    # --- declarations -----------------------------------------------------

    def _walk_declarations(self, raw_file: JsonObject, view: FileView, first_id: int) -> _FileContext:
        ctx = _FileContext(path=view["path"], language=view["language"])
        self._collect(raw_file.get("declarations"), "", 0, ctx, first_id)
        return ctx

    def _collect(self, entries: object, owner: str, depth: int, ctx: _FileContext, first_id: int) -> None:
        """Flatten declarations and their members in source order (members follow their container)."""
        if not isinstance(entries, list):
            return
        for raw in entries:
            if not isinstance(raw, dict):
                ctx.skipped += 1
                continue
            ctx.keys.update(raw)
            name = self._str(raw.get("qualified_name")) or self._str(raw.get("name")) or "(unnamed)"
            kind = self._str(raw.get("kind")).lower() or "unknown"
            row_owner, row_depth = owner, depth
            if not owner:  # entry of "declarations": nested containers carry their scope in the qualified name
                row_owner = self._owner_of(self._str(raw.get("name")), name)
                row_depth = ctx.depths[row_owner] + 1 if row_owner in ctx.depths else 0
            row = self._declaration(raw, kind, name, row_owner, row_depth, ctx, first_id + len(ctx.rows))
            if row["cat"] == "container" and self._is_repeated_container(row, bool(owner), ctx):
                continue
            ctx.depths[name] = row_depth
            ctx.rows.append(row)
            self._collect(raw.get("members"), name, row_depth + 1, ctx, first_id)

    def _is_repeated_container(self, row: DeclView, nested: bool, ctx: _FileContext) -> bool:
        """Skip the alternate placement of a container already shown in this file."""
        identity = (row["kind"], row["name"], row["start"], row["end"])
        if (*identity, not nested) in ctx.seen:
            return True
        ctx.seen.add((*identity, nested))
        return False

    def _owner_of(self, simple: str, qualified: str) -> str:
        """`Repo.label` with name `label` -> `Repo` (any of . : # / $ as separator)."""
        if simple and qualified != simple and qualified.endswith(simple):
            return qualified[: -len(simple)].rstrip(".:#/$")
        return ""

    def _declaration(
        self, raw: JsonObject, kind: str, name: str, owner: str, depth: int, ctx: _FileContext, idx: int
    ) -> DeclView:
        cat = self._category(raw, kind)
        members = raw.get("members")
        span = self._dict(raw.get("span"))
        return {
            "id": idx,
            "path": ctx.path,
            "language": ctx.language,
            "kind": kind,
            "cat": cat,
            "name": name,
            "owner": owner,
            "depth": depth,
            "visibility": self._str(raw.get("visibility")),
            "modifiers": self._text_list(raw.get("modifiers")),
            "abstract": raw.get("is_abstract") is True,
            "bases": self._text_list(raw.get("bases")),
            "interfaces": self._text_list(raw.get("interfaces")),
            "signature": self._signature(raw, cat),
            "members": sum(1 for m in members if isinstance(m, dict)) if isinstance(members, list) else None,
            "comments": self._text_list(raw.get("comments")),
            "source": self._str(raw.get("source")).rstrip(),
            "start": self._int(span.get("start_byte")),
            "end": self._int(span.get("end_byte")),
            "line": self._int(raw.get("line")),
            "text": "",
        }

    def _category(self, raw: JsonObject, kind: str) -> str:
        """Shape first (it is reliable), then the kind name (the only hint at levels 1-2)."""
        if isinstance(raw.get("members"), list) or "is_abstract" in raw:
            return "container"
        if "parameters" in raw or "return_type" in raw or "declaration_keyword" in raw:
            return "callable"
        if kind in _CONTAINER_KINDS:
            return "container"
        if kind in _CALLABLE_KINDS:
            return "callable"
        if kind in _ATTRIBUTE_KINDS or "type" in raw:
            return "attribute"
        return "other"

    def _signature(self, raw: JsonObject, cat: str) -> str:
        """`def label(value: int) -> str` / `LIMIT: int`; empty when the level carries no signature data."""
        simple = self._str(raw.get("name"))
        if cat == "callable" and isinstance(raw.get("parameters"), list):
            args = ", ".join(self._parameter_text(p) for p in raw["parameters"] if isinstance(p, dict))
            sig = f"{simple}({args})"
            if keyword := self._str(raw.get("declaration_keyword")):
                sig = f"{keyword} {sig}"
            if ret := self._str(raw.get("return_type")):
                sig += f" -> {ret}"
            return sig
        if cat == "attribute" and (typ := self._str(raw.get("type"))):
            return f"{simple}: {typ}"
        return ""

    def _parameter_text(self, p: JsonObject) -> str:
        name, typ, default = self._str(p.get("name")), self._str(p.get("type")), p.get("default")
        text = f"{name}: {typ}" if name and typ else name or typ
        return f"{text} = {self._str(default)}" if default is not None else text

    # --- level 5 evidence -------------------------------------------------

    def _find_rows(self, raw_file: JsonObject, view: FileView, first_id: int) -> list[FindView]:
        rows: list[FindView] = []
        for result in self._dict_list(raw_file.get("find_results")):
            rule = self._str(result.get("id")) or self._str(result.get("title")) or "(rule)"
            title = self._str(result.get("title")) or rule
            for match in self._dict_list(result.get("matches")):
                rows.append({
                    "id": first_id + len(rows),
                    "path": view["path"],
                    "language": view["language"],
                    "kind": rule,
                    "name": title,
                    "line": self._int(match.get("line")),
                    "text": self._str(match.get("text")).rstrip(),
                })
        return rows

    def _tag_rows(self, raw_file: JsonObject, view: FileView, first_id: int) -> list[TagView]:
        rows: list[TagView] = []
        for tag in self._dict_list(raw_file.get("comment_tags")):
            label = self._str(tag.get("tag")) or "(tag)"
            rows.append({
                "id": first_id + len(rows),
                "path": view["path"],
                "language": view["language"],
                "kind": label,
                "name": label,
                "line": self._int(tag.get("line")),
                "text": self._str(tag.get("text")).strip(),
            })
        return rows

    def _export_rows(self, raw_file: JsonObject, view: FileView, first_id: int) -> list[ExportView]:
        rows: list[ExportView] = []
        for exp in self._dict_list(raw_file.get("exports")):
            binding, module = self._str(exp.get("binding")), self._str(exp.get("module"))
            rows.append({
                "id": first_id + len(rows),
                "path": view["path"],
                "language": view["language"],
                "kind": "export",
                "name": self._str(exp.get("name")) or "(unnamed)",
                "binding": binding,
                "module": module,
                "line": self._int(exp.get("line")),
                "text": f"{binding} {module}".strip(),
            })
        return rows

    def _relation_rows(self, raw: object, files: list[FileView]) -> list[RelationView]:
        languages = {f["path"]: f["language"] for f in files if f["path"]}
        rows: list[RelationView] = []
        for event in self._dict_list(raw):
            source, target = self._dict(event.get("source")), self._dict(event.get("target"))
            path = self._str(source.get("path"))
            module = self._str(event.get("module"))
            target_name = (
                self._str(target.get("qualified_name")) or self._str(event.get("target_name")) or module
            )
            expr = self._str(event.get("expression")).strip()
            binding = self._str(event.get("binding"))
            rows.append({
                "id": len(rows),
                "path": path,
                "language": languages.get(path, ""),
                "kind": self._str(event.get("kind")).lower() or "unknown",
                "name": self._str(source.get("qualified_name")) or "(file level)",
                "target": target_name or "(unresolved)",
                "module": module,
                "binding": binding,
                "line": self._int(event.get("line")),
                "expr": expr,
                "text": " ".join(s for s in (target_name, self._str(target.get("path")), expr, module, binding) if s),
            })
        return rows

    # --- coercion helpers -------------------------------------------------

    @staticmethod
    def _dict(v: object) -> JsonObject:
        return v if isinstance(v, dict) else {}

    @staticmethod
    def _dict_list(v: object) -> list[JsonObject]:
        return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []

    @staticmethod
    def _str(v: object) -> str:
        """Scalars as text; null and containers (wrong type) as empty."""
        if isinstance(v, str):
            return v
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return str(v)
        return ""

    @staticmethod
    def _optional_text(v: object) -> str:
        return v.strip() if isinstance(v, str) else ""

    @staticmethod
    def _text_list(v: object) -> list[str]:
        """List of non-empty strings; objects contribute their `name` / `qualified_name`."""
        if not isinstance(v, list):
            return []
        out = []
        for x in v:
            if isinstance(x, dict):
                x = x.get("qualified_name") or x.get("name")
            text = x.strip() if isinstance(x, str) else ""
            if text:
                out.append(text)
        return out

    @staticmethod
    def _int(v: object) -> int | None:
        if isinstance(v, bool) or not isinstance(v, (int, float, str)):
            return None
        try:
            return int(v)
        except (TypeError, ValueError, OverflowError):  # OverflowError: JSON "Infinity"
            return None
