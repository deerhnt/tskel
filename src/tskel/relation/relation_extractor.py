"""Collect relation evidence from an already parsed source tree."""

from dataclasses import replace

from tree_sitter import Node

from ..language_handlers.language_handler import LanguageHandler
from .relation_models import RelationFact
from .relation_syntax import RelationSyntax


class RelationExtractor:
    """Associate lexical scopes with syntax evidence without guessing runtime types."""

    _PRIMITIVES = frozenset({"int", "float", "double", "bool", "boolean", "str", "string", "number", "char", "byte"})

    def __init__(self, handler: LanguageHandler, relation_syntax: RelationSyntax | None = None) -> None:
        self._handler = handler
        self._syntax = relation_syntax if relation_syntax is not None else RelationSyntax(handler)

    def extract(self, root: Node, source: bytes) -> list[RelationFact]:
        """Return value-only facts; callers may release the tree after extraction."""
        if root.has_error:
            raise ValueError("relation analysis requires a source tree without parse errors")
        facts: list[RelationFact] = []
        self._visit(root, source, "", "<module>", facts)
        return sorted(
            (
                fact
                for fact in facts
                if not (
                    fact.kind in {"storage", "use"} and fact.target_is_type and fact.target.lower() in self._PRIMITIVES
                )
            ),
            key=lambda fact: fact.start_byte,
        )

    def extract_inheritance(self, root: Node, source: bytes) -> list[RelationFact]:
        """Collect raw class base/interface inheritance facts without altering extract()."""
        if root.has_error:
            return []
        facts: list[RelationFact] = []
        pending = [(root, "")]
        while pending:
            node, owner = pending.pop()
            if node.type in self._handler.comment_node_types:
                continue
            next_owner = owner
            if self._handler.is_class_node(node):
                name = self._handler.extract_name(node, source)
                if name:
                    next_owner = f"{owner}.{name}" if owner else name
                    scope = owner or "<module>"
                    bases, interfaces = self._handler.get_inheritance_types(node, source)
                    for raw_base in (*bases, *interfaces):
                        facts.append(RelationFact(
                            "inheritance", raw_base, node.start_point.row + 1, node.start_byte,
                            scope, target_is_type=True, source_expression=raw_base,
                        ))
            pending.extend((child, next_owner) for child in reversed(node.named_children))
        return facts

    def _visit(self, node: Node, source: bytes, owner: str, scope: str, facts: list[RelationFact]) -> None:
        """Append facts while establishing class and function scope boundaries."""
        if node.type in self._handler.comment_node_types:
            return
        facts.extend(self._file_facts(node, source))
        if self._handler.is_class_node(node):
            name = self._handler.extract_name(node, source)
            if name:
                prefix = owner if scope in {owner, "<module>"} else scope
                owner = f"{prefix}.{name}" if prefix else name
                facts.append(RelationFact("declaration", owner, node.start_point.row + 1, node.start_byte))
                scope = owner
                facts.extend(self._syntax.retained_parameters(node, source, owner, scope))
        if self._handler.is_function_node(node):
            owner, scope = self._function_scope(node, source, owner, scope, facts)
            facts.extend(self._syntax.retained_parameters(node, source, owner, scope))
            self._function(node, source, owner, scope, facts)
            return
        self._expression(node, source, owner, scope, {}, set(), set(), "", facts)
        for child in node.named_children:
            self._visit(child, source, owner, scope, facts)

    def _function_scope(
        self, node: Node, source: bytes, owner: str, scope: str, facts: list[RelationFact]
    ) -> tuple[str, str]:
        """Establish function ownership and append its lexical binding evidence."""
        name = self._handler.extract_name(node, source) or "<anonymous>"
        if scope not in {owner, "<module>"}:
            facts.append(RelationFact("binding", name, node.start_point.row + 1, node.start_byte, scope))
            owner, scope = "", f"{scope}.{name}"
        elif not owner:
            facts.append(RelationFact("binding", name, node.start_point.row + 1, node.start_byte, "<module>"))
            scope = name
        if self._handler.is_external_method(node) and "." in name:
            owner = name.rsplit(".", 1)[0]
            scope = name
        elif owner:
            scope = name if name.startswith(owner + ".") else f"{owner}.{name}"
        return owner, scope

    def _file_facts(self, node: Node, source: bytes) -> list[RelationFact]:
        """Retain original import syntax without retaining parser nodes."""
        facts = self._syntax.file_facts(node, source)
        text = self._handler.get_text(node, source) if any(fact.kind == "import" for fact in facts) else ""
        normalized = facts
        for index, fact in enumerate(facts):
            expression = text if fact.kind == "import" else ""
            if fact.expression == expression:
                continue
            if normalized is facts:
                normalized = facts.copy()
            normalized[index] = replace(fact, expression=expression)
        return normalized

    def _body_nodes(self, function: Node) -> list[Node]:
        """Exclude nested function/class scopes from the current binding environment."""
        nodes: list[Node] = []
        pending = list(reversed(function.named_children))
        while pending:
            node = pending.pop()
            nodes.append(node)
            if self._handler.is_function_node(node) or self._handler.is_class_node(node):
                continue
            if node.type in self._handler.comment_node_types:
                continue
            pending.extend(reversed(node.named_children))
        return nodes

    def _function(self, function: Node, source: bytes, owner: str, scope: str, facts: list[RelationFact]) -> None:
        """Append method evidence after identifying retained and shadowed parameters."""
        parameters = self._handler.parameters(function, source)
        nodes = self._body_nodes(function)
        receiver = self._handler.receiver_name(function, source)
        retained, shadowed, local_bindings = self._function_bindings(nodes, source, parameters, receiver)
        parameters = {name: target for name, target in parameters.items() if name not in shadowed}
        for node in nodes:
            if self._handler.is_function_node(node) or self._handler.is_class_node(node):
                self._visit(node, source, owner, scope, facts)
                continue
            facts.extend(self._file_facts(node, source))
            self._expression(node, source, owner, scope, parameters, retained, local_bindings, receiver, facts)

    def _function_bindings(
        self, nodes: list[Node], source: bytes, parameters: dict[str, str], receiver: str
    ) -> tuple[set[str], set[str], set[str]]:
        """Return retained parameters, rebound parameters, and local binding names."""
        retained: set[str] = set()
        shadowed: set[str] = set()
        local_bindings: set[str] = set()
        for node in nodes:
            left, right = self._handler.assignment(node)
            if left is None or right is None:
                continue
            binding = self._handler.identifier(right, source)
            local = self._handler.identifier(left, source)
            if local:
                local_bindings.add(local)
            if self._handler.instance_field(left, source, receiver) and binding in parameters:
                retained.add(binding)
            elif self._handler.identifier(left, source) in parameters:
                shadowed.add(self._handler.identifier(left, source))
        return retained, shadowed, local_bindings

    def _expression(
        self,
        node: Node,
        source: bytes,
        owner: str,
        scope: str,
        parameters: dict[str, str],
        retained: set[str],
        local_bindings: set[str],
        instance_receiver: str,
        facts: list[RelationFact],
    ) -> None:
        """Append observed storage, construction, and receiver-use events."""
        left, right = self._handler.assignment(node)
        local = self._handler.identifier(left, source)
        if local:
            facts.append(RelationFact("binding", local, node.start_point.row + 1, node.start_byte, scope))
        if not self._handler.supports_class_relations:
            return
        field = self._handler.instance_field(left, source, instance_receiver)
        if owner and field and right is not None:
            storage = self._storage_fact(node, source, scope, parameters, field, right)
            if storage is not None:
                facts.append(storage)
        target, explicit = self._handler.creation(node, source)
        if not explicit and target in (parameters.keys() | local_bindings):
            target = ""
        if target:
            facts.append(
                RelationFact(
                    "creation",
                    target,
                    node.start_point.row + 1,
                    node.start_byte,
                    scope,
                    target_is_type=explicit,
                    expression=f"new {target}",
                    source_expression=self._handler.get_text(node, source),
                )
            )
            if explicit:
                return
        member_call = self._member_call_fact(node, source, scope, parameters, retained, local_bindings)
        if member_call is not None:
            facts.append(member_call)

    def _storage_fact(
        self, node: Node, source: bytes, scope: str, parameters: dict[str, str], field: str, right: Node
    ) -> RelationFact | None:
        """Describe an instance field retaining a non-primitive function parameter."""
        binding = self._handler.identifier(right, source)
        if binding not in parameters or parameters[binding] in self._PRIMITIVES:
            return None
        target = parameters[binding]
        return RelationFact(
            "storage",
            target or binding,
            node.start_point.row + 1,
            node.start_byte,
            scope,
            binding=field,
            target_is_type=bool(target),
            expression=f"{field} = {binding}",
            source_expression=self._handler.get_text(node, source),
        )

    def _member_call_fact(
        self,
        node: Node,
        source: bytes,
        scope: str,
        parameters: dict[str, str],
        retained: set[str],
        local_bindings: set[str],
    ) -> RelationFact | None:
        """Classify a receiver call without treating retained or shadowed values as temporary collaborators."""
        receiver, member = self._handler.member_call(node, source)
        if not receiver or not member:
            return None
        if receiver in parameters:
            target = parameters[receiver]
            if target in self._PRIMITIVES or receiver in retained:
                return None
            return RelationFact(
                "use",
                target or receiver,
                node.start_point.row + 1,
                node.start_byte,
                scope,
                binding=receiver,
                target_is_type=bool(target),
                expression=f"call {receiver}.{member}",
                source_expression=self._handler.get_text(node, source),
            )
        if receiver in local_bindings:
            return None
        return RelationFact(
            "class_access",
            receiver,
            node.start_point.row + 1,
            node.start_byte,
            scope,
            binding=member,
            expression=f"call {receiver}.{member}",
            source_expression=self._handler.get_text(node, source),
        )
