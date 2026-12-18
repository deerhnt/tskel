"""Associate relation facts within the already selected source set."""

from __future__ import annotations

from collections import defaultdict
from pathlib import PurePosixPath
import os
import posixpath
import re
from typing import TYPE_CHECKING

from .relation_models import DisplayRelation, RelationConfigure, RelationFact

if TYPE_CHECKING:
    from ..extraction.result import ExtractionResult


class RelationResolver:
    """Associate explicit bindings conservatively into outgoing and incoming relations."""

    _EVENT_KINDS = {
        "storage": "references",
        "use": "call_instance",
        "creation": "create_instance",
        "inheritance": "inheritance",
        "class_access": "call_static",
    }

    def resolve(self, files: list[tuple[str, list[RelationFact]]]) -> dict[str, list[DisplayRelation]]:
        """Index selected declarations once; never read imported files or choose ambiguous names."""
        normalized = [(path.replace(os.sep, "/"), facts) for path, facts in files]
        paths = {path for path, _facts in normalized}
        declarations, imports, exports, bindings = self._index_facts(normalized)
        output: dict[str, list[DisplayRelation]] = {path: [] for path, _ in normalized}
        for path, facts in normalized:
            for fact in facts:
                if fact.kind in {"import", "export"}:
                    output[path].append(self._file_relation(path, fact, paths))
                    continue
                if fact.kind in {"declaration", "binding"}:
                    continue
                relation, target_file = self._class_relation(path, fact, declarations, imports, exports, paths, bindings)
                if relation is None:
                    continue
                output[path].append(relation)
                if target_file and target_file != path:
                    output[target_file].append(self._incoming_relation(relation, target_file, declarations))
        for path in output:
            output[path] = list(dict.fromkeys(output[path]))
            output[path].sort(key=lambda relation: (relation.incoming, relation.source_file, relation.start_byte))
        return output

    def resolve_structure(
        self, files: list[tuple[ExtractionResult, str]], settings: RelationConfigure,
    ) -> dict[str, list[DisplayRelation]]:
        """Add declared-base requests while retaining the original selected-file binding facts."""
        facts: dict[str, list[RelationFact]] = {}
        for result, raw_path in files:
            path = raw_path.replace(os.sep, "/")
            original = list(result.relation_facts if settings.enable else result.structure.symbols)
            declarations = {(fact.target, fact.start_byte) for fact in original if fact.kind == "declaration"}
            original.extend(fact for fact in result.structure.symbols if fact.kind == "declaration"
                            and (fact.target, fact.start_byte) not in declarations)
            facts[path] = original
            for declaration in result.structure.classes:
                for raw_base in declaration.bases:
                    for base in self._base_names(raw_base):
                        original.append(RelationFact(
                            "inheritance", base, 0, declaration.start_byte,
                            declaration.qualified_name.rpartition(".")[0] or "<module>",
                            target_is_type=True, source_expression=raw_base,
                        ))
        return self.resolve(list(facts.items()))

    def resolve_match_relations(
        self, files: list[tuple[ExtractionResult, str]],
    ) -> dict[str, list[DisplayRelation]]:
        """Resolve relation facts plus normalized inheritance facts for match-relation expansion."""
        facts: list[tuple[str, list[RelationFact]]] = []
        for result, raw_path in files:
            path = raw_path.replace(os.sep, "/")
            combined = list(result.relation_facts)
            for fact in result.inheritance_facts:
                for base in self._base_names(fact.target):
                    combined.append(RelationFact(
                        "inheritance", base, fact.line, fact.start_byte,
                        fact.scope, target_is_type=True, source_expression=fact.source_expression,
                    ))
            facts.append((path, combined))
        return self.resolve(facts)

    def _base_names(self, raw_base: str) -> list[str]:
        """Split a source base list without splitting generic type arguments."""
        text = re.sub(r"^(?:extends|implements)\s+", "", raw_base.strip())
        parts: list[str] = []
        start = 0
        depth = 0
        for index, character in enumerate(text):
            if character in "[<":
                depth += 1
            elif character in "]>":
                depth = max(0, depth - 1)
            elif character == "," and depth == 0:
                parts.append(text[start:index])
                start = index + 1
        parts.append(text[start:])
        return [re.split(r"[<\[]", part, maxsplit=1)[0].strip() for part in parts if part.strip()]

    def _index_facts(self, files: list[tuple[str, list[RelationFact]]]) -> tuple[
        dict[tuple[str, str], list[RelationFact]], dict[tuple[str, str], list[RelationFact]],
        dict[tuple[str, str], list[RelationFact]], set[tuple[str, str, str]],
    ]:
        """Build declaration, import, export, and lexical-binding indexes once."""
        declarations: dict[tuple[str, str], list[RelationFact]] = defaultdict(list)
        imports: dict[tuple[str, str], list[RelationFact]] = defaultdict(list)
        exports: dict[tuple[str, str], list[RelationFact]] = defaultdict(list)
        bindings: set[tuple[str, str, str]] = set()
        for path, facts in files:
            for fact in facts:
                if fact.kind == "declaration":
                    declarations[path, fact.target].append(fact)
                elif fact.kind == "import" and fact.binding:
                    imports[path, fact.binding].append(fact)
                elif fact.kind == "export" and fact.binding:
                    exports[path, fact.binding].append(fact)
                elif fact.kind == "binding":
                    bindings.add((path, fact.scope, fact.target))
        return declarations, imports, exports, bindings

    def _file_relation(self, path: str, fact: RelationFact, paths: set[str]) -> DisplayRelation:
        """Associate one explicit import or export with its selected-file target."""
        destination = self._module_file(path, fact.module, paths) if fact.kind == "import" else ""
        return DisplayRelation(
            fact.kind, "<module>", self._file_target(fact, destination), fact.line, path,
            start_byte=fact.start_byte, expression=fact.expression, target_file=destination,
            via=fact.binding, target_name=fact.target, module=fact.module,
        )

    def _class_relation(
        self, path: str, fact: RelationFact, declarations: dict[tuple[str, str], list[RelationFact]],
        imports: dict[tuple[str, str], list[RelationFact]], exports: dict[tuple[str, str], list[RelationFact]],
        paths: set[str], bindings: set[tuple[str, str, str]],
    ) -> tuple[DisplayRelation | None, str]:
        """Resolve one class event conservatively and return its target file when identified."""
        shadowed = fact.kind in {"class_access", "creation", "inheritance"} and self._is_shadowed(path, fact, bindings)
        target, target_file, known = ("", "", False) if shadowed else self._target(path, fact, declarations, imports, exports, paths)
        if fact.kind == "class_access" and not known:
            return None, ""
        if fact.kind == "creation" and not (fact.target_is_type or known):
            return None, ""
        unresolved = shadowed or (not known and not fact.target_is_type)
        if unresolved:
            role = "constructor" if fact.kind == "creation" else "parameter"
            target = f"{role}: {fact.target} (target class unknown)"
        kind = self._EVENT_KINDS[fact.kind]
        relation = DisplayRelation(kind, fact.scope, target, fact.line, path, fact.binding,
                                   start_byte=fact.start_byte, expression=fact.expression,
                                   target_file=target_file, source_expression=fact.source_expression,
                                   target_name=fact.target)
        return relation, target_file

    def _incoming_relation(
        self, relation: DisplayRelation, target_file: str,
        declarations: dict[tuple[str, str], list[RelationFact]],
    ) -> DisplayRelation:
        """Anchor a cross-file reference to the already identified target declaration."""
        declaration = declarations[target_file, relation.target.partition("::")[2]][0]
        return DisplayRelation(
            relation.kind, relation.source, relation.target, relation.line, relation.source_file,
            relation.via, incoming=True, start_byte=relation.start_byte, expression=relation.expression,
            target_start_byte=declaration.start_byte, source_expression=relation.source_expression,
        )

    def _file_target(self, fact: RelationFact, destination: str) -> str:
        """Associate explicit file targets with selected module paths when unique."""
        target = fact.module or fact.target
        if fact.kind == "import":
            alias = f" as {fact.binding}" if fact.binding != fact.target else ""
            target = fact.module + (f" {{{fact.target}{alias}}}" if fact.target else "")
            if destination:
                target += f" -> {destination}"
        elif fact.module:
            target = f"{fact.target} as {fact.binding} from {fact.module}"
        elif fact.binding and fact.binding != fact.target:
            target = f"{fact.target} as {fact.binding}"
        return target

    def _is_shadowed(self, path: str, fact: RelationFact, bindings: set[tuple[str, str, str]]) -> bool:
        """Treat observed lexical rebinding conservatively, without flow-sensitive guesses."""
        name = fact.target.split(".", 1)[0]
        scope = fact.scope
        while scope:
            if (path, scope, name) in bindings:
                return True
            scope = scope.rpartition(".")[0]
        return (path, "<module>", name) in bindings

    def _target(self, path: str, fact: RelationFact,
                declarations: dict[tuple[str, str], list[RelationFact]],
                imports: dict[tuple[str, str], list[RelationFact]],
                exports: dict[tuple[str, str], list[RelationFact]], paths: set[str]) -> tuple[str, str, bool]:
        """Resolve only declarations established by lexical scope or explicit import bindings."""
        name = fact.target.strip("'\"").strip().removeprefix("&mut ").strip("*&? ")
        if fact.kind in {"storage", "use"} and not fact.target_is_type:
            return "", "", False
        local = self._local_target(path, name, fact.scope, declarations)
        return local if local[0] else self._import_target(path, name, declarations, imports, exports, paths)

    def _local_target(
        self, path: str, name: str, scope: str, declarations: dict[tuple[str, str], list[RelationFact]],
    ) -> tuple[str, str, bool]:
        """Resolve lexical declarations without selecting an ambiguous simple name."""
        while True:
            qualified = f"{scope}.{name}" if scope and scope != "<module>" else name
            candidates = declarations.get((path, qualified), [])
            if candidates:
                return (f"{path}::{qualified}", path, True) if len(candidates) == 1 else (f"named type: {name} (declaration not resolved)", "", False)
            if not scope:
                break
            scope = scope.rpartition(".")[0]
        return "", "", False

    def _import_target(
        self, path: str, name: str, declarations: dict[tuple[str, str], list[RelationFact]],
        imports: dict[tuple[str, str], list[RelationFact]], exports: dict[tuple[str, str], list[RelationFact]],
        paths: set[str],
    ) -> tuple[str, str, bool]:
        """Resolve explicit import bindings through selected-file exports."""
        bindings = imports.get((path, name), [])
        member = ""
        if not bindings and "." in name:
            namespace, member = name.split(".", 1)
            bindings = imports.get((path, namespace), [])
        if len(bindings) == 1:
            binding = bindings[0]
            target_file = self._module_file(path, binding.module, paths)
            target_name = member if member and binding.target in {"", "*"} else binding.target
            if target_file:
                resolved_file, resolved_name = self._export_target(target_file, target_name, declarations, exports, paths, set())
                if resolved_file:
                    return f"{resolved_file}::{resolved_name}", resolved_file, True
        return f"named type: {name} (declaration not resolved)", "", False

    def _export_target(self, path: str, name: str,
                       declarations: dict[tuple[str, str], list[RelationFact]],
                       exports: dict[tuple[str, str], list[RelationFact]],
                       paths: set[str], visited: set[tuple[str, str]]) -> tuple[str, str]:
        """Follow explicit exports with cycle protection; wildcard exports stay unresolved."""
        key = path, name
        if key in visited:
            return "", ""
        visited.add(key)
        exported = exports.get(key, [])
        if not exported and PurePosixPath(path).suffix in {".js", ".jsx", ".ts", ".tsx"}:
            return "", ""
        if len(exported) == 1:
            fact = exported[0]
            name = fact.target
            if fact.module:
                destination = self._module_file(path, fact.module, paths)
                return self._export_target(destination, name, declarations, exports, paths, visited) if destination else ("", "")
        if len(declarations.get((path, name), [])) == 1:
            return path, name
        return "", ""

    def _module_file(self, path: str, module: str, paths: set[str]) -> str:
        """Match only an unambiguous literal import path within selected inputs."""
        suffix = PurePosixPath(path).suffix
        parent = posixpath.dirname(path)
        if suffix in {".py", ".py3"}:
            dots = len(module) - len(module.lstrip("."))
            if dots:
                base = parent
                for _ in range(dots - 1):
                    base = posixpath.dirname(base)
                stem = posixpath.join(base, module[dots:].replace(".", "/"))
            else:
                stem = module.replace(".", "/")
            choices = (stem + ".py", stem + ".py3", posixpath.join(stem, "__init__.py"))
        elif module.startswith("."):
            stem = posixpath.normpath(posixpath.join(parent, module))
            choices = (stem,) if PurePosixPath(stem).suffix else tuple(stem + ext for ext in (".js", ".jsx", ".ts", ".tsx"))
        else:
            return ""
        matched = [candidate for candidate in choices if candidate in paths]
        return matched[0] if len(matched) == 1 else ""
