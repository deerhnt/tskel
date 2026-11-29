"""C#-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_c_sharp as tscsharp

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


_CS_CONTAINER_KINDS: dict[str, str] = {
    'class_declaration': 'class',
    'interface_declaration': 'interface',
    'struct_declaration': 'struct',
    'record_declaration': 'record',
    'enum_declaration': 'enum',
}


class CSharpHandler(LanguageHandler):
    """Handles .cs: C# classes, interfaces, structs, records, enums, methods, and constants."""

    EXTENSIONS = ('cs',)

    INSTANCE_FIELD_PATTERN = 'this\\.[\\w$]+'

    STYLE = LanguageStyle(
        "csharp",
        parameter_pattern="{type} {name}", return_pattern="{type} ", return_first=True, visibility=True,
        source_language='cs',
    )

    _import_types = {'using_directive'}

    _constructor_node_types = {'constructor_declaration'}

    def __init__(self) -> None:
        super().__init__(
            'cs',
            tscsharp.language,
            set(_CS_CONTAINER_KINDS),
            {'method_declaration', 'constructor_declaration'},
        )

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return _CS_CONTAINER_KINDS.get(node.type, 'class')

    def _parameter_group_node(self, container: Node, group: list[Node], primary: Node) -> Node:
        """Read the sibling type/name fields of a params array from its container."""
        return container if group[0].type == 'params' else primary

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        base_list = self.find_child_by_type(class_node, 'base_list')
        if base_list is None:
            return []
        return [self.get_text(child, source) for child in base_list.named_children]

    def _modifiers(self, node: Node, source: bytes) -> list[str]:
        return [
            self.get_text(child, source).strip()
            for child in node.children
            if child.type == 'modifier'
        ]

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        """Read declared member access while retaining implicit interface visibility."""
        mods = set(self._modifiers(func_node, source))
        if 'private' in mods:
            return 'private'
        if 'protected' in mods:
            return 'protected'
        if 'public' in mods:
            return 'public'
        if 'internal' in mods:
            return 'internal'
        parent = func_node.parent
        owner = parent.parent if parent is not None else None
        if owner is not None and owner.type == 'interface_declaration':
            return 'public'
        return 'private'

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        rt = func_node.child_by_field_name('returns') or func_node.child_by_field_name('type')
        return f': {self.get_text(rt, source)}' if rt else ''

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        mods = self._modifiers(func_node, source)
        return [m for m in mods if m in {'static', 'abstract', 'async', 'virtual', 'override', 'sealed'}]

    @property
    def const_node_types(self) -> set[str]:
        return {'field_declaration'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        mods = set(self._modifiers(node, source))
        if 'const' not in mods and not ('static' in mods and 'readonly' in mods):
            return None
        var_decl = self.find_child_by_type(node, 'variable_declaration')
        if var_decl is None:
            return None
        type_node = var_decl.child_by_field_name('type')
        declarator = self.find_child_by_type(var_decl, 'variable_declarator')
        name_node = declarator.child_by_field_name('name') if declarator is not None else None
        if name_node is None:
            return None
        type_text = self.get_text(type_node, source) if type_node else ''
        return f'{type_text} {self.get_text(name_node, source)}'.strip()

    def format_constants(self, node: Node, source: bytes) -> list[str]:
        """Render every constant declarator owned by this source declaration."""
        if not self.format_const(node, source):
            return []
        return [f'{member.type_name} {member.name}'.strip() for member in self.parse_attributes(node, source)]
