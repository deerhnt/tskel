"""Shared source-syntax operations for concrete language adapters."""

import re
from typing import ClassVar

from tree_sitter import Node


class LanguageSyntax:
    """Read AST syntax values through overridable hooks without owning parser state."""

    INSTANCE_FIELD_PATTERN: ClassVar[str] = ""
    LITERAL_IMPORT_PATTERN: ClassVar[str] = ""

    _ASSIGNMENTS = frozenset({
        "assignment", "assignment_expression", "variable_declarator", "init_declarator",
        "assignment_statement", "property_declaration", "property_definition", "val_definition",
        "field_definition", "public_field_definition", "property_element",
    })

    _CREATIONS = frozenset({"new_expression", "object_creation_expression", "struct_expression", "composite_literal", "instance_expression"})

    _CALLS = frozenset({"call", "call_expression", "function_call", "invocation_expression", "method_invocation", "member_call_expression", "scoped_call_expression"})

    _import_types: ClassVar[set[str]] = set()
    _export_types: ClassVar[set[str]] = set()
    _constructor_calls: ClassVar[bool] = False

    def get_parameter_nodes(self, node: Node) -> list[Node]:
        """Expose source parameter nodes to structured extraction without rendering them."""
        parameters = self._get_params_node(node)
        if parameters is None:
            parameters = self._parameter_container(node)
        if parameters is node:
            return [child for child in node.named_children if child.type == "parameter"]
        return list(parameters.named_children) if parameters is not None else []

    def get_return_type_node(self, node: Node) -> Node | None:
        """Read return-type fields or an explicit return annotation from the source header."""
        for field in ("return_type", "returns", "result", "type"):
            result = node.child_by_field_name(field)
            if result is not None:
                return result
        annotation = False
        for child in node.children:
            if child.type == "type_annotation":
                return child
            if child.type in {"block", "statement_block", "function_body", "body_statement"}:
                return None
            if child.type in {":", "->"}:
                annotation = True
            elif annotation and child.is_named:
                return child
        return None

    def _is_receiver_parameter(self, node: Node, name: str) -> bool:
        return False

    def _normalize_identifier(self, name: str) -> str:
        return name

    def _callee_node(self, node: Node) -> Node | None:
        return self.field(node, "function")

    def _member_access_nodes(self, function: Node) -> tuple[Node | None, Node | None]:
        receiver = self.field(function, "object", "value", "operand", "target", "path", "argument", "expression")
        member = self.field(function, "property", "attribute", "field", "name", "suffix")
        return receiver, member

    def _annotation_text(self, node: Node | None, source: bytes) -> str:
        if node is None:
            return ""
        if node.type == "type_annotation" and node.named_children:
            node = node.named_children[0]
        return self.get_text(node, source)

    def _get_params_node(self, func_node: Node) -> Node | None:
        """Return the parameters child node for a function definition."""
        return func_node.child_by_field_name('parameters')

    def get_text(self, node: Node, source: bytes) -> str:
        return source[node.start_byte:node.end_byte].decode('utf-8', errors='replace')

    def extract_name(self, node: Node, source: bytes) -> str | None:
        name_node = node.child_by_field_name('name')
        if name_node:
            return source[name_node.start_byte:name_node.end_byte].decode(
                'utf-8', errors='replace'
            )
        return None

    def has_child_type(self, node: Node, *child_types: str) -> bool:
        """Return True when node has a direct child matching any given type."""
        target_types = set(child_types)
        return any(child.type in target_types for child in node.children)

    def find_child_by_type(self, node: Node, *child_types: str) -> Node | None:
        """Return the first direct child matching any given type."""
        target_types = set(child_types)
        return next((child for child in node.children if child.type in target_types), None)

    def field(self, node: Node, *names: str) -> Node | None:
        """Return the first available grammar field from the supplied alternatives."""
        for name in names:
            found = node.child_by_field_name(name)
            if found is not None:
                return found
        return None

    def descendants(self, node: Node) -> list[Node]:
        """Return named descendants in source order for a single grammar operation."""
        found: list[Node] = []
        pending = [node]
        while pending:
            current = pending.pop()
            found.append(current)
            pending.extend(reversed(current.named_children))
        return found

    def identifier(self, node: Node | None, source: bytes) -> str:
        """Extract a simple binding through declarator wrappers."""
        if node is None:
            return ""
        direct = self.get_text(node, source).strip()
        direct = self._normalize_identifier(direct)
        if re.fullmatch(r"[\w@]+", direct):
            return direct
        name = self.field(node, "name", "pattern", "declarator")
        if name is not None and name.id != node.id:
            return self.identifier(name, source)
        return ""

    def parameters(self, function: Node, source: bytes) -> dict[str, str]:
        """Map simple source parameter bindings to their explicit type annotations."""
        result: dict[str, str] = {}
        for parameter in self.get_parameter_nodes(function):
            name = self.field(parameter, "name", "pattern", "declarator")
            if name is None:
                name = next((child for child in parameter.named_children
                             if child.type in {"identifier", "simple_identifier", "variable_name"}), parameter)
            binding = self.identifier(name, source)
            if not binding or self._is_receiver_parameter(parameter, binding):
                continue
            type_node = self.field(parameter, "type")
            if type_node is None:
                type_node = next((child for child in parameter.named_children
                                  if child.type in {"type_annotation", "user_type"}), None)
            result[binding] = self._annotation_text(type_node, source)
        return result

    def _parameter_container(self, function: Node) -> Node | None:
        """Search the header only, so nested functions cannot supply outer parameters."""
        body = self.field(function, "body")
        pending = list(reversed(function.named_children))
        while pending:
            node = pending.pop()
            if body is not None and node.id == body.id:
                continue
            if node.type in {"block", "statement_block", "function_body", "body_statement", "constructor_body"}:
                continue
            if node.type in {"parameters", "formal_parameters", "parameter_list", "function_value_parameters", "method_parameters"}:
                return node
            pending.extend(reversed(node.named_children))
        return None

    def assignment(self, node: Node) -> tuple[Node | None, Node | None]:
        """Return assignment operands for supported declaration and expression shapes."""
        if node.type not in self._ASSIGNMENTS:
            return None, None
        left = self.field(node, "left", "name", "pattern", "declarator", "target", "property")
        right = self.field(node, "right", "value", "result")
        if left is None and node.named_children:
            left = node.named_children[0]
        return left, right

    def receiver_name(self, function: Node, source: bytes) -> str:
        """Return an explicit receiver binding when the grammar supports one."""
        return ""

    def instance_field(self, node: Node | None, source: bytes, receiver: str = "") -> str:
        """Recognize instance storage using the concrete language's source pattern."""
        if node is None:
            return ""
        text = self.get_text(node, source).strip()
        if self.INSTANCE_FIELD_PATTERN and re.fullmatch(self.INSTANCE_FIELD_PATTERN, text):
            return text
        if receiver and re.fullmatch(re.escape(receiver) + r"\.[\w$]+", text):
            return text
        return ""

    def creation(self, node: Node, source: bytes) -> tuple[str, bool]:
        """Distinguish explicit construction from calls requiring class binding proof."""
        if node.type in self._CREATIONS:
            target = self.field(node, "constructor", "type", "name")
            if target is None and node.named_children:
                target = node.named_children[0]
            return (self.get_text(target, source) if target else ""), True
        if node.type in self._CALLS:
            function = self._callee_node(node)
            if function is not None and self._constructor_calls:
                text = self.get_text(function, source)
                if re.fullmatch(r"[\w.\\:]+", text):
                    return text, False
        return "", False

    def member_call(self, node: Node, source: bytes) -> tuple[str, str]:
        """Normalize a member call to receiver and member text, without inferring its type."""
        if node.type not in self._CALLS:
            return "", ""
        function = self._callee_node(node)
        if function is not None:
            receiver, member = self._member_access_nodes(function)
        else:
            receiver = self.field(node, "object", "receiver", "scope")
            member = self.field(node, "name", "method")
        return (self._normalize_identifier(self.get_text(receiver, source)) if receiver else "",
                self.get_text(member, source).lstrip(".") if member else "")

    def property_parameters(self, node: Node, source: bytes) -> list[Node]:
        """Return parameter nodes whose syntax declares instance fields."""
        return []

    def property_parameter_binding(self, parameter: Node, source: bytes) -> tuple[str, Node | None]:
        """Read the stored parameter name and its optional declared type node."""
        name = self.field(parameter, "name", "pattern")
        if name is None:
            name = next((n for n in parameter.named_children
                         if n.type in {"identifier", "simple_identifier"}), None)
        type_node = self.field(parameter, "type")
        if type_node is None:
            type_node = next((n for n in parameter.named_children
                              if n.type in {"user_type", "type_annotation"}), None)
        return self.get_text(name, source) if name is not None else "", type_node

    def get_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Return imported (target, local binding, module) syntax without relation facts."""
        if node.type not in self._import_types:
            return []
        return self._read_import_bindings(node, source)

    def get_export_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Return exported (target, public binding, module) syntax without relation facts."""
        if node.type not in self._export_types:
            return []
        return [(" ".join(self.get_text(node, source).split()), "", "")]

    def _read_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Retain recognized native import syntax without inventing symbol bindings."""
        text = self.get_text(node, source)
        bindings: list[tuple[str, str, str]] = []
        target = ' '.join(text.split())
        quoted = re.search('["\'<]([^"\'>]+)["\'>]', text)
        module = quoted.group(1) if quoted else re.sub('^(?:import|using|use|#include)\\s+', '', target).rstrip(';')
        bindings.append(('', '', module))
        return bindings

    def _literal_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Require literal module strings rather than evaluating variable arguments."""
        text = self.get_text(node, source)
        match = re.fullmatch(self.LITERAL_IMPORT_PATTERN, text)
        if match is None:
            return []
        return [('', '', match.group(1))]
