"""Kotlin-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_kotlin as tskotlin

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


_KT_TYPE_NODES = {'user_type', 'nullable_type', 'function_type', 'dynamic_type'}


class KotlinHandler(LanguageHandler):
    """Handles .kt and .kts: classes, interfaces, objects, functions, constructors, and constants."""

    EXTENSIONS = ('kt', 'kts')

    INSTANCE_FIELD_PATTERN = 'this\\.[\\w$]+'

    STYLE = LanguageStyle(
        "kotlin", "fun ",
        visibility=True, constructor_keyword="", constant_prefix="const val ",
        source_language='kt',
    )

    _import_types = {'import'}
    _constructor_calls = True

    _constructor_node_types = {'secondary_constructor'}

    def __init__(self) -> None:
        super().__init__(
            'kt',
            tskotlin.language,
            {'class_declaration', 'object_declaration'},
            {'function_declaration', 'secondary_constructor'},
            extensions=self.EXTENSIONS,
        )

    def get_container_kind(self, node: Node, source: bytes) -> str:
        if node.type == 'object_declaration':
            return 'object'
        if self.has_child_type(node, 'interface'):
            return 'interface'
        if self.has_child_type(node, 'enum'):
            return 'enum'
        return 'class'

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        specifiers = self.find_child_by_type(class_node, 'delegation_specifiers')
        if specifiers is None:
            return []
        parents: list[str] = []
        for spec in specifiers.named_children:
            if spec.type != 'delegation_specifier':
                continue
            target = self.find_child_by_type(spec, 'user_type', 'constructor_invocation')
            if target is not None and target.type == 'constructor_invocation':
                target = self.find_child_by_type(target, 'user_type') or target
            if target is not None:
                parents.append(self.get_text(target, source))
        return parents

    def extract_name(self, node: Node, source: bytes) -> str | None:
        if node.type == 'secondary_constructor':
            return 'constructor'
        name = super().extract_name(node, source)
        if name:
            return name
        ident = self.find_child_by_type(node, 'identifier', 'type_identifier', 'simple_identifier')
        return self.get_text(ident, source) if ident is not None else None

    def _get_params_node(self, func_node: Node) -> Node | None:
        return self.find_child_by_type(func_node, 'function_value_parameters')

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        params_node = self._get_params_node(func_node)
        after_params = params_node is None
        seen_colon = False
        for child in func_node.children:
            if params_node is not None and child.id == params_node.id:
                after_params = True
                continue
            if not after_params:
                continue
            if child.type == ':':
                seen_colon = True
                continue
            if seen_colon and child.type in _KT_TYPE_NODES:
                return f': {self.get_text(child, source)}'
        return ''

    def _modifier_tokens(self, node: Node, source: bytes) -> list[str]:
        modifiers = self.find_child_by_type(node, 'modifiers')
        if modifiers is None:
            return []
        return [self.get_text(child, source).strip() for child in modifiers.named_children]

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        mods = set(self._modifier_tokens(func_node, source))
        if 'private' in mods:
            return 'private'
        if 'protected' in mods:
            return 'protected'
        if 'internal' in mods:
            return 'internal'
        return 'public'

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        mods = self._modifier_tokens(func_node, source)
        return [m for m in mods if m in {'abstract', 'suspend', 'override', 'open', 'final', 'inline'}]

    @property
    def const_node_types(self) -> set[str]:
        return {'property_declaration'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        mods = set(self._modifier_tokens(node, source))
        if 'const' not in mods:
            return None
        var_decl = self.find_child_by_type(node, 'variable_declaration')
        if var_decl is None:
            return None
        return self.get_text(var_decl, source).strip()

    def property_parameters(self, node: Node, source: bytes) -> list[Node]:
        """Select primary constructor parameters with val or var field declarations."""
        if node.type != "class_declaration":
            return []
        constructor = next((n for n in node.named_children if n.type == "primary_constructor"), None)
        if constructor is None:
            return []
        return [n for n in self.descendants(constructor) if n.type == "class_parameter"
                and any(c.type in {"val", "var"} for c in n.children)]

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
