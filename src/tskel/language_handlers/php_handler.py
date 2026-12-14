"""PHP-specific Tree-sitter extraction behavior."""

from tree_sitter import Node

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


class PhpStyle(LanguageStyle):
    """Render PHP variable prefixes for parameters translated from another style."""

    def _parameter_name(self, name: str) -> str:
        return "$" + super()._parameter_name(name)


class PhpHandler(LanguageHandler):
    """Handles .php: PHP native type hints on parameters and return types."""

    EXTENSIONS = ('php',)
    GRAMMAR_MODULE = "tree_sitter_php"
    GRAMMAR_FUNCTION = "language_php"

    INSTANCE_FIELD_PATTERN = '\\$this->[\\w$]+'

    STYLE = PhpStyle(
        "php", "function ",
        parameter_pattern="{type} {name}", bases_pattern=" extends {bases}", visibility=True,
        interfaces_pattern=" implements {bases}",
        source_language='php',
    )

    _import_types = {'namespace_use_declaration'}

    _constructor_names = {'__construct'}

    def __init__(self) -> None:
        super().__init__(
            'php',
            {'class_declaration', 'interface_declaration'},
            {'function_definition', 'method_declaration'},
        )

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        bases, interfaces = self.get_inheritance_types(class_node, source)
        return list(bases + interfaces)

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return 'interface' if node.type == 'interface_declaration' else 'class'

    def get_structure_kind(self, node: Node, source: bytes) -> str:
        """Retain traits as distinct declarations in structured output."""
        if node.type == 'trait_declaration':
            return 'trait'
        return super().get_structure_kind(node, source)

    def get_inheritance_types(self, node: Node, source: bytes) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Keep interface parents separate from class bases for native rendering."""
        bases: list[str] = []
        interfaces: list[str] = []
        for clause in node.named_children:
            if clause.type == 'base_clause':
                bases.extend(self.get_text(child, source) for child in clause.named_children)
            elif clause.type == 'class_interface_clause':
                interfaces.extend(self.get_text(child, source) for child in clause.named_children)
        return tuple(bases), tuple(interfaces)

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        for child in func_node.children:
            if child.type in ('visibility_modifier', 'modifier'):
                text = self.get_text(child, source).lower()
                if text in ('private', 'protected', 'public'):
                    return text
        return 'public'

    def _normalize_identifier(self, name: str) -> str:
        return name.lstrip('$')

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        type_name = self.get_return_type_text(func_node, source)
        return ': ' + type_name if type_name else ''

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        mods = []
        for child in func_node.children:
            if child.type == 'static_modifier':
                mods.append('static')
            elif child.type == 'abstract_modifier':
                mods.append('abstract')
            elif child.type == 'final_modifier':
                mods.append('final')
        return mods

    @property
    def const_node_types(self) -> set[str]:
        return {'const_declaration'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        for child in node.named_children:
            if child.type == 'const_element':
                name_node = child.child_by_field_name('name')
                if name_node is None and child.named_children:
                    name_node = child.named_children[0]
                if name_node:
                    return self.get_text(name_node, source)
        return None

    def format_constants(self, node: Node, source: bytes) -> list[str]:
        """Render every constant declarator owned by this source declaration."""
        if not self.format_const(node, source):
            return []
        return [member.name for member in self.parse_attributes(node, source)]
