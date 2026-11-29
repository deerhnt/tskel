"""Extract structured declarations directly from an existing syntax tree."""

from dataclasses import replace

from tree_sitter import Node

from .comment_extractor import CommentExtractor, CommentType
from ..language_handlers import LanguageHandler
from ..relation.relation_models import RelationFact
from ..relation.relation_syntax import RelationSyntax
from ..models import ClassDeclaration, FileStructure, MemberDeclaration


class StructureExtractor:
    """Detach class/member metadata without reading or interpreting rendered lines."""

    def __init__(
        self, handler: LanguageHandler, comment_types: set[CommentType], public_only: bool = False,
        comment_extractor: CommentExtractor | None = None,
        relation_syntax: RelationSyntax | None = None,
    ) -> None:
        self._handler = handler
        self._syntax = relation_syntax if relation_syntax is not None else RelationSyntax(handler)
        self._comment_types = comment_types
        self._public_only = public_only
        self._comments = comment_extractor if comment_extractor is not None else CommentExtractor(handler.comment_node_types)

    def extract(self, root: Node, source: bytes) -> FileStructure:
        """Collect value-only metadata; retain no parser nodes after this call."""
        classes: list[ClassDeclaration] = []
        source_containers: list[ClassDeclaration] = []
        class_names: list[str] = []
        symbols: list[RelationFact] = []
        file_docs = self._documentation(root, source, CommentType.GLOBAL)
        global_docs = list(file_docs)
        functions: list[MemberDeclaration] = []
        attributes: list[MemberDeclaration] = []
        external_members: list[tuple[str, MemberDeclaration]] = []
        external_bases: list[tuple[str, tuple[str, ...]]] = []
        pending = [(root, "")]
        while pending:
            node, owner = pending.pop()
            symbols.extend(self._symbol_facts(node, source, owner))
            kind = self._container_kind(node, source)
            if kind:
                declaration = self._class(node, source, owner, kind)
                if declaration is None:
                    continue
                if kind in {"module", "union", "type", "trait"}:
                    source_containers.append(declaration)
                else:
                    classes.append(declaration)
                if self._handler.is_class_node(node) and self._handler.get_container_kind(node, source) == "class":
                    class_names.append(declaration.qualified_name)
                owner = declaration.qualified_name
                symbols.append(RelationFact("declaration", owner, node.start_point.row + 1, node.start_byte))
            elif self._handler.is_function_node(node):
                if self._handler.is_external_method(node):
                    member = self._callable(node, source, is_method=True)
                    name = self._handler.extract_name(node, source) or ""
                    if member is not None and "." in name:
                        external_members.append((name.rsplit(".", 1)[0], member))
                elif not owner:
                    function = self._callable(node, source, is_method=False)
                    if function is not None:
                        functions.append(function)
                        global_docs.extend(function.documentation)
                    else:
                        global_docs.extend(self._documentation(node, source, CommentType.GLOBAL))
                continue
            elif node.type in self._handler.const_node_types and self._handler.is_external_method(node):
                for member in self._attributes(node, source):
                    if '.' in member.name:
                        target, name = member.name.rsplit('.', 1)
                        external_members.append((target, replace(member, name=name)))
                continue
            elif not owner and node.type in self._handler.const_node_types and self._is_attribute(node, source):
                attributes.extend(member for member in self._attributes(node, source, CommentType.GLOBAL)
                                  if member.is_constant)
            else:
                _, interfaces = self._handler.get_inheritance_types(node, source)
                if interfaces:
                    target = self._handler.extract_name(node, source)
                    if target:
                        external_bases.append((target, interfaces))
            pending.extend((child, owner) for child in reversed(node.named_children))
        classes = self._attach_external_members(classes, external_members)
        classes = self._attach_external_bases(classes, external_bases)
        return FileStructure(
            tuple(classes), tuple(symbols), tuple(global_docs), tuple(class_names),
            tuple(functions), self._handler.extension.lstrip("."), tuple(attributes), file_docs,
            tuple(source_containers),
        )

    def _attach_external_bases(
        self, classes: list[ClassDeclaration], implementations: list[tuple[str, tuple[str, ...]]],
    ) -> list[ClassDeclaration]:
        """Attach explicit implementations only to an unambiguous local declaration."""
        for target, interfaces in implementations:
            matches = [index for index, item in enumerate(classes) if item.qualified_name == target]
            if len(matches) == 1:
                index = matches[0]
                bases = tuple(dict.fromkeys(classes[index].bases + interfaces))
                implemented = tuple(dict.fromkeys(classes[index].interfaces + interfaces))
                classes[index] = replace(classes[index], bases=bases, interfaces=implemented)
        return classes

    def _symbol_facts(self, node: Node, source: bytes, owner: str) -> list[RelationFact]:
        """Keep import and lexical rebinding evidence needed by declared-base resolution."""
        facts = self._syntax.file_facts(node, source)
        left, _right = self._handler.assignment(node)
        name = self._handler.identifier(left, source)
        if self._handler.is_function_node(node):
            name = self._handler.extract_name(node, source) or ""
        if name:
            facts.append(RelationFact("binding", name, node.start_point.row + 1, node.start_byte, owner or "<module>"))
        return facts

    def _container_kind(self, node: Node, source: bytes) -> str:
        """Recognize source-only containers as well as diagram containers."""
        kind = self._handler.get_structure_kind(node, source)
        if not kind and self._handler.is_class_node(node):
            return self._handler.get_container_kind(node, source)
        return kind

    def _class(self, node: Node, source: bytes, owner: str, kind: str) -> ClassDeclaration | None:
        name = self._handler.extract_name(node, source)
        if not name:
            return None
        qualified = f"{owner}.{name}" if owner else name
        members = self._members(node, source)
        abstract = any("abstract" in member.modifiers for member in members)
        class_modifiers = tuple(self._handler.get_method_modifiers(node, source))
        abstract = abstract or "abstract" in class_modifiers
        abstract = abstract or any(child.type == "abstract" for child in node.children)
        modifiers = next((child for child in node.named_children if child.type == "modifiers"), None)
        if modifiers is not None:
            abstract = abstract or any(child.type == "abstract" for child in modifiers.children)
        bases, interfaces = self._handler.get_inheritance_types(node, source)
        return ClassDeclaration(
            name, qualified, kind, node.start_byte, node.end_byte,
            bases + interfaces,
            tuple(member for member in members if member.is_attribute or not self._public_only or member.visibility == "public"),
            self._documentation(node, source, CommentType.CLASS), abstract,
            class_modifiers, self._container_visibility(node), self._handler.get_declaration_source(node, source),
            interfaces, line=node.start_point.row + 1,
        )

    def _container_visibility(self, node: Node) -> str:
        """Read explicit access tokens from the declaration or its modifier group."""
        tokens = list(node.children)
        for child in node.named_children:
            if child.type in {"modifiers", "visibility_modifier", "access_modifier"}:
                tokens.extend(child.children)
        return next((token.type for token in tokens if token.type in {
            "public", "protected", "private", "internal", "fileprivate",
        }), "")

    def _members(self, container: Node, source: bytes) -> list[MemberDeclaration]:
        members: list[MemberDeclaration] = []
        pending = list(reversed(container.named_children))
        while pending:
            node = pending.pop()
            if self._container_kind(node, source):
                continue
            if self._handler.is_function_node(node):
                member = self._callable(node, source, is_method=True)
                if member is not None:
                    members.append(member)
                continue
            if self._is_attribute(node, source):
                members.extend(self._attributes(node, source))
                continue
            pending.extend(reversed(node.named_children))
        return members

    def _callable(self, node: Node, source: bytes, is_method: bool) -> MemberDeclaration | None:
        """Retain source parameters while keeping receiver-free diagram signatures."""
        member = self._handler.parse_function(node, source)
        if member is None:
            return None
        parameters = tuple(parameter for parameter in member.parameter_declarations if not parameter.is_receiver)
        return replace(
            member, name=member.name.rsplit(".", 1)[-1] if is_method else member.name,
            parameters=tuple(parameter.source for parameter in parameters), parameter_declarations=parameters,
            source_parameters=member.parameter_declarations if parameters != member.parameter_declarations else (),
            is_method=is_method,
            start_byte=node.start_byte, end_byte=node.end_byte, line=node.start_point.row + 1,
            source=self._handler.get_declaration_source(node, source),
            documentation=self._documentation(node, source, CommentType.METHOD if is_method else CommentType.GLOBAL),
        )

    def _is_attribute(self, node: Node, source: bytes) -> bool:
        if node.type in {"field_declaration", "field_definition", "public_field_definition", "property_declaration",
                         "property_signature", "property_element", "enum_constant", "enum_variant", "enumerator"}:
            return True
        if node.type == "expression_statement" and any(child.type == "assignment" for child in node.named_children):
            return True
        if node.type in self._handler.const_node_types:
            return bool(self._handler.format_const(node, source))
        return False

    def _attributes(
        self, node: Node, source: bytes, scope: CommentType = CommentType.METHOD,
    ) -> list[MemberDeclaration]:
        documentation = self._documentation(node, source, scope)
        global_docs = ()
        if scope is CommentType.METHOD and not self._includes_comments(scope):
            global_docs = self._documentation(node, source, CommentType.GLOBAL)
        return [
            self._document_attribute(member, documentation, global_docs)
            for member in self._handler.parse_attributes(node, source)
        ]

    def _document_attribute(
        self, member: MemberDeclaration, documentation: tuple[str, ...], global_docs: tuple[str, ...],
    ) -> MemberDeclaration:
        """Preserve text's global scope for recognized constant comments."""
        global_docs = global_docs if member.is_constant else ()
        if member.documentation == documentation and member.global_documentation == global_docs:
            return member
        return replace(member, documentation=documentation, global_documentation=global_docs)

    def _includes_comments(self, scope: CommentType) -> bool:
        return CommentType.ALL in self._comment_types or scope in self._comment_types

    def _documentation(self, node: Node, source: bytes, scope: CommentType) -> tuple[str, ...]:
        if not self._includes_comments(scope):
            return ()
        anchor = node
        if node.parent is not None and node.parent.type == self._handler.decorated_definition_type:
            anchor = node.parent
        lines = self._comments.extract_lines(self._handler.get_comment_anchor_node(anchor), source)
        if not lines:
            content = self._handler.get_docstring_content_node(node)
            if content is not None:
                lines = self._comments.normalize_text(self._handler.get_text(content, source))
        return tuple(lines)

    def _attach_external_members(
        self, classes: list[ClassDeclaration], members: list[tuple[str, MemberDeclaration]],
    ) -> list[ClassDeclaration]:
        """Attach explicit receiver/impl methods only to an unambiguous local container."""
        attachments: dict[int, list[MemberDeclaration]] = {}
        for owner, member in members:
            if self._public_only and not member.is_attribute and member.visibility != "public":
                continue
            matches = [index for index, item in enumerate(classes) if item.qualified_name == owner]
            if len(matches) == 1:
                index = matches[0]
                attachments.setdefault(index, []).append(member)
        for index, attached in attachments.items():
            classes[index] = replace(classes[index], members=classes[index].members + tuple(attached))
        return classes
