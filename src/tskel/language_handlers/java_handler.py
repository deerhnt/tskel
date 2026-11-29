"""Java-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_java as tsjava

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


class JavaHandler(LanguageHandler):
    """Handles .java: class/method with Java type hints."""

    EXTENSIONS = ('java',)

    INSTANCE_FIELD_PATTERN = r'this\.[\w$]+'

    STYLE = LanguageStyle(
        "java",
        parameter_pattern="{type} {name}", return_pattern="{type} ", return_first=True,
        bases_pattern=" extends {bases}", visibility=True, constant_prefix="static final ",
        interfaces_pattern=" implements {bases}",
        source_language='java',
    )

    _import_types = {'import_declaration'}
    _export_types = {'exports_module_directive'}

    _constructor_node_types = {'constructor_declaration'}

    def __init__(self) -> None:
        super().__init__(
            'java',
            tsjava.language,
            {'class_declaration', 'interface_declaration'},
            {'method_declaration', 'constructor_declaration'},
        )

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        bases, interfaces = self.get_inheritance_types(class_node, source)
        return list(bases + interfaces)

    def _modifiers_text(self, node: Node, source: bytes) -> str:
        mod = self.find_child_by_type(node, 'modifiers')
        return self.get_text(mod, source) if mod else ''

    def get_inheritance_types(self, node: Node, source: bytes) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Detach inheritance types without their extends/implements keywords."""
        superclass = node.child_by_field_name('superclass')
        bases = tuple(self.get_text(child, source) for child in superclass.named_children) if superclass else ()
        interfaces: list[str] = []
        for clause in node.named_children:
            if clause.type not in {'super_interfaces', 'extends_interfaces'}:
                continue
            for child in clause.named_children:
                types = child.named_children if child.type == 'type_list' else [child]
                interfaces.extend(self.get_text(item, source) for item in types)
        if node.type == 'interface_declaration':
            return bases + tuple(interfaces), ()
        return bases, tuple(interfaces)

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        text = self._modifiers_text(func_node, source)
        if 'private' in text:
            return 'private'
        if 'protected' in text:
            return 'protected'
        return 'public'

    def get_structure_visibility(self, node: Node, source: bytes) -> str:
        if node.type == "enum_constant":
            return "public"
        modifiers = self._modifiers_text(node, source).split()
        if not set(modifiers) & {"public", "protected", "private"}:
            if node.parent is None or node.parent.type != "interface_body":
                return "package"
        return self.get_visibility(node, source)

    def is_public_method(self, func_node: Node, source: bytes) -> bool:
        modifiers = self.find_child_by_type(func_node, 'modifiers')
        modifier_types = {child.type for child in modifiers.children} if modifiers else set()
        if 'public' in modifier_types:
            return True
        if modifier_types & {'private', 'protected'}:
            return False
        return func_node.parent is not None and func_node.parent.type == 'interface_body'


    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        rt = func_node.child_by_field_name('type')
        return (': ' + self.get_text(rt, source)) if rt else ''

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        text = self._modifiers_text(func_node, source)
        return [m for m in text.split() if m in {'static', 'abstract', 'final'}]

    @property
    def const_node_types(self) -> set[str]:
        return {'field_declaration'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        modifiers = self._modifiers_text(node, source)
        if 'static' not in modifiers or 'final' not in modifiers:
            return None
        ignored_types = {'modifiers', 'variable_declarator', ';'}
        type_node = next(
            (child for child in node.children if child.is_named and child.type not in ignored_types),
            None,
        )
        for child in node.named_children:
            if child.type == 'variable_declarator':
                name_node = child.child_by_field_name('name')
                if name_node:
                    type_name = self.get_text(type_node, source) if type_node else ''
                    return f'{type_name} {self.get_text(name_node, source)}'.strip()
        return None

    def format_constants(self, node: Node, source: bytes) -> list[str]:
        """Render every constant declarator owned by this source declaration."""
        if not self.format_const(node, source):
            return []
        return [f'{member.type_name} {member.name}'.strip() for member in self.parse_attributes(node, source)]
