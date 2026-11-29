"""Go-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_go as tsgo

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


class GoHandler(LanguageHandler):
    """Handles .go: structs, interfaces, functions, and owner-qualified receiver methods."""

    EXTENSIONS = ('go',)

    STYLE = LanguageStyle(
        "go", "func ",
        parameter_pattern="{name} {type}", return_pattern=" {type}",
        source_language='go',
    )

    _import_types = {'import_spec'}

    def __init__(self) -> None:
        super().__init__(
            'go',
            tsgo.language,
            {'type_spec'},
            {'function_declaration', 'method_declaration', 'method_elem'},
        )

    def get_container_kind(self, node: Node, source: bytes) -> str:
        type_node = node.child_by_field_name('type')
        if type_node is not None:
            if type_node.type == 'struct_type':
                return 'struct'
            if type_node.type == 'interface_type':
                return 'interface'
        return 'type'

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        """Read embedded interface names without treating struct embedding as inheritance."""
        type_node = class_node.child_by_field_name('type')
        if type_node is None or type_node.type != 'interface_type':
            return []
        return [self.get_text(element.named_children[0], source) for element in type_node.named_children
                if element.type == 'type_elem' and len(element.named_children) == 1
                and element.named_children[0].type in {'type_identifier', 'qualified_type', 'generic_type'}]

    def _declaration_header_end(self, node: Node) -> int:
        """Exclude the body nested under a struct or interface type."""
        declared_type = node.child_by_field_name("type") if node.type == "type_spec" else None
        if declared_type is not None and declared_type.type in {"struct_type", "interface_type"}:
            body = self.find_child_by_type(declared_type, "field_declaration_list", "{")
            if body is not None:
                return body.start_byte
        return super()._declaration_header_end(node)

    def get_comment_anchor_node(self, node: Node) -> Node:
        if node.type == 'type_spec' and node.parent is not None and node.parent.type == 'type_declaration':
            return node.parent
        return node

    def is_external_method(self, node: Node) -> bool:
        return node.type == 'method_declaration'

    def receiver_name(self, function: Node, source: bytes) -> str:
        """Read the declared receiver variable without substituting its owner type."""
        receiver = function.child_by_field_name('receiver')
        if receiver is None:
            return ''
        name = next((node for node in self.descendants(receiver) if node.type == 'identifier'), None)
        return self.get_text(name, source) if name is not None else ''

    def extract_name(self, node: Node, source: bytes) -> str | None:
        name = super().extract_name(node, source)
        if not name or node.type != 'method_declaration':
            return name
        owner = self._extract_receiver_type(node, source)
        return f'{owner}.{name}' if owner else name

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        raw_name = super().extract_name(func_node, source) or ''
        if raw_name and raw_name[0].isupper():
            return 'public'
        return 'private'

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        result_node = func_node.child_by_field_name('result')
        return f': {self.get_text(result_node, source)}' if result_node else ''

    def _extract_receiver_type(self, method_node: Node, source: bytes) -> str | None:
        receiver = method_node.child_by_field_name('receiver')
        if receiver is None:
            return None
        for child in receiver.named_children:
            if child.type == 'parameter_declaration':
                type_node = child.child_by_field_name('type')
                if type_node is not None:
                    return self.get_text(type_node, source).lstrip('*').strip()
        return None

    def parameters(self, function: Node, source: bytes) -> dict[str, str]:
        """Expand each Go name sharing one explicit parameter type."""
        result = super().parameters(function, source)
        for parameter in self.get_parameter_nodes(function):
            type_node = parameter.child_by_field_name('type')
            if type_node is None:
                continue
            for name in parameter.children_by_field_name('name'):
                result[self.get_text(name, source)] = self.get_text(type_node, source)
        return result
