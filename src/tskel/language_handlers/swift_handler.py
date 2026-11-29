"""Swift-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_swift as tsswift

from ..models import MemberDeclaration
from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


_SWIFT_TYPE_NODES = {
    'user_type',
    'tuple_type',
    'optional_type',
    'array_type',
    'dictionary_type',
    'function_type',
    'opaque_type',
    'existential_type',
}


class SwiftStyle(LanguageStyle):
    """Render Swift effects after parameters instead of before the declaration."""

    def _signature_effects(self, member: MemberDeclaration) -> str:
        effects = [modifier for modifier in member.modifiers if modifier in {"async", "throws", "rethrows"}]
        return " " + " ".join(effects) if effects else ""

    def _modifier_names(self, member: MemberDeclaration) -> list[str]:
        allowed = set(super()._modifier_names(member)) | {'class'}
        return [modifier for modifier in member.modifiers if modifier in allowed and modifier != 'async']


class SwiftHandler(LanguageHandler):
    """Handles .swift: classes, structs, enums, protocols, initializers, and extension methods."""

    EXTENSIONS = ('swift',)

    INSTANCE_FIELD_PATTERN = 'self\\.[\\w$]+'

    STYLE = SwiftStyle(
        "swift", "func ",
        return_pattern=" -> {type}", visibility=True, constructor_keyword="", constant_prefix="static let ",
        source_language='swift',
    )

    _import_types = {'import_declaration'}
    _constructor_calls = True

    _constructor_node_types = {'init_declaration'}

    def __init__(self) -> None:
        super().__init__(
            'swift',
            tsswift.language,
            {'class_declaration', 'protocol_declaration'},
            {'function_declaration', 'protocol_function_declaration', 'init_declaration'},
        )

    def is_class_node(self, node: Node) -> bool:
        if node.type == 'protocol_declaration':
            return True
        if node.type == 'class_declaration':
            kind = node.child_by_field_name('declaration_kind')
            return kind is not None and kind.type != 'extension'
        return False

    def get_container_kind(self, node: Node, source: bytes) -> str:
        if node.type == 'protocol_declaration':
            return 'protocol'
        kind = node.child_by_field_name('declaration_kind')
        if kind is not None and kind.type in ('class', 'struct', 'enum', 'actor'):
            return kind.type
        return 'class'

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        parents: list[str] = []
        for child in class_node.children:
            if child.type == 'inheritance_specifier':
                target = child.child_by_field_name('inherits_from')
                if target is not None:
                    parents.append(self.get_text(target, source))
        return parents

    def is_external_method(self, node: Node) -> bool:
        return self._enclosing_extension_node(node) is not None

    def extract_name(self, node: Node, source: bytes) -> str | None:
        if node.type == 'init_declaration':
            base_name = 'init'
        else:
            name_node = node.child_by_field_name('name')
            base_name = self.get_text(name_node, source) if name_node is not None else None
        if not base_name:
            return None
        ext_node = self._enclosing_extension_node(node)
        if ext_node is not None:
            owner_node = ext_node.child_by_field_name('name')
            if owner_node is not None:
                return f'{self.get_text(owner_node, source)}.{base_name}'
        return base_name

    def _get_params_node(self, func_node: Node) -> Node | None:
        return func_node

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        seen_arrow = False
        for child in func_node.children:
            if child.type == '->':
                seen_arrow = True
                continue
            if seen_arrow and child.type in _SWIFT_TYPE_NODES:
                return f' -> {self.get_text(child, source)}'
        return ''

    def _modifier_tokens(self, node: Node, source: bytes) -> list[str]:
        modifiers = self.find_child_by_type(node, 'modifiers')
        if modifiers is None:
            return []
        return [self.get_text(child, source).strip() for child in modifiers.named_children]

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        """Retain explicit restricted access independently of the default outline policy."""
        mods = set(self._modifier_tokens(func_node, source))
        if 'private' in mods or 'fileprivate' in mods:
            return 'private'
        if 'internal' in mods:
            return 'internal'
        return 'public'

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        mods = self._modifier_tokens(func_node, source)
        return [m for m in mods if m in {'static', 'class', 'async', 'final', 'override'}] + [
            child.type for child in func_node.children if child.type in {'class', 'async', 'throws', 'rethrows'}
        ]

    @property
    def const_node_types(self) -> set[str]:
        return {'property_declaration'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        mods = set(self._modifier_tokens(node, source))
        if 'static' not in mods:
            return None
        binding = self.find_child_by_type(node, 'value_binding_pattern')
        if binding is None or self.get_text(binding, source).strip() != 'let':
            return None
        name_node = node.child_by_field_name('name')
        if name_node is None:
            return None
        type_ann = self.find_child_by_type(node, 'type_annotation')
        type_text = self.get_text(type_ann, source) if type_ann is not None else ''
        return f'{self.get_text(name_node, source)}{type_text}'

    def _enclosing_extension_node(self, node: Node) -> Node | None:
        parent = node.parent
        owner = parent.parent if parent is not None else None
        if owner is not None and owner.type == 'class_declaration':
            kind = owner.child_by_field_name('declaration_kind')
            if kind is not None and kind.type == 'extension':
                return owner
        return None

    def _callee_node(self, node: Node) -> Node | None:
        """Read call targets stored as direct named children by this grammar."""
        return super()._callee_node(node) or (node.named_children[0] if node.named_children else None)

    def _member_access_nodes(self, function: Node) -> tuple[Node | None, Node | None]:
        """Read navigation operands when the grammar omits member access fields."""
        receiver, member = super()._member_access_nodes(function)
        if receiver is None and function.type == 'navigation_expression' and len(function.named_children) >= 2:
            return function.named_children[0], function.named_children[-1]
        return receiver, member

    def assignment(self, node: Node) -> tuple[Node | None, Node | None]:
        """Read the final initializer child when this grammar has no value field."""
        left, right = super().assignment(node)
        if right is None and node.type == 'property_declaration' and node.named_children:
            right = node.named_children[-1]
        return left, right
