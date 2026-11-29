"""C++-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_cpp as tscpp

from ..models import MemberDeclaration
from .c_handler import CHandler
from ..language_parser.language_styles import LanguageStyle


_CPP_CONTAINER_KINDS: dict[str, str] = {
    'class_specifier': 'class',
    'struct_specifier': 'struct',
    'union_specifier': 'union',
    'enum_specifier': 'enum',
}


class CppStyle(LanguageStyle):
    """Render C++ member qualifiers after their parameter list."""

    def _signature_effects(self, member: MemberDeclaration) -> str:
        qualifiers = [modifier for modifier in member.modifiers if modifier in {"const", "volatile", "final", "override"}]
        return " " + " ".join(qualifiers) if qualifiers else ""

    def _modifier_names(self, member: MemberDeclaration) -> list[str]:
        return [modifier for modifier in super()._modifier_names(member) if modifier not in {'final', 'override'}]


class CppHandler(CHandler):
    """Handles .cpp and .hpp (plus .h with --lang cpp): C++ classes, structs, methods, and constants."""

    EXTENSIONS = ('cpp', 'hpp')

    INSTANCE_FIELD_PATTERN = 'this->[\\w$]+'

    STYLE = CppStyle(
        "cpp",
        parameter_pattern="{type} {name}", return_pattern="{type} ", return_first=True, visibility=True,
        constant_prefix="static const ",
        source_language='cpp',
    )

    supports_class_relations = True

    def __init__(self) -> None:
        super().__init__(
            'cpp',
            tscpp.language,
            class_types=set(_CPP_CONTAINER_KINDS),
            function_types={'function_definition', 'field_declaration', 'declaration'},
            extensions=self.EXTENSIONS,
            discovery_extensions=('cpp', 'hpp', 'h'),
        )

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return _CPP_CONTAINER_KINDS.get(node.type, 'class')

    def is_function_node(self, node: Node) -> bool:
        """Recognize class prototypes without including global forward declarations."""
        if node.type == 'function_definition':
            return True
        if node.type == 'field_declaration':
            return self._find_function_declarator(node) is not None
        if node.type == 'declaration' and node.parent is not None and node.parent.type == 'field_declaration_list':
            return self._find_function_declarator(node) is not None
        return False

    def is_external_method(self, node: Node) -> bool:
        func_declarator = self._find_function_declarator(node)
        if func_declarator is None:
            return False
        declarator = func_declarator.child_by_field_name('declarator')
        return declarator is not None and declarator.type == 'qualified_identifier'

    def _format_declarator_name(self, declarator: Node, source: bytes) -> str:
        text = self.get_text(declarator, source).strip()
        if declarator.type == 'qualified_identifier':
            return text.replace('::', '.')
        return text

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        clause = self.find_child_by_type(class_node, 'base_class_clause')
        if clause is None:
            return []
        return [
            self.get_text(child, source)
            for child in clause.named_children
            if child.type != 'access_specifier'
        ]

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        prev = func_node.prev_sibling
        while prev is not None:
            if prev.type == 'access_specifier':
                text = self.get_text(prev, source).strip()
                if text in ('public', 'protected', 'private'):
                    return text
            prev = prev.prev_sibling
        parent = func_node.parent
        owner = parent.parent if parent is not None else None
        if owner is not None and owner.type == 'class_specifier':
            return 'private'
        return 'public'


    def is_trivial_constructor(self, func_node: Node, source: bytes) -> bool:
        if not self._is_constructor(func_node, source):
            return False
        params_node = self._get_params_node(func_node)
        if params_node is not None and params_node.named_children:
            return False
        body = func_node.child_by_field_name('body')
        return body is not None and not body.named_children

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        mods = super().get_method_modifiers(func_node, source)
        default_val = func_node.child_by_field_name('default_value')
        pure_virtual = default_val is not None and self.get_text(default_val, source).strip() == '0'
        if self.has_child_type(func_node, 'virtual') and not pure_virtual:
            mods.append('virtual')
        declarator = self._find_function_declarator(func_node)
        if declarator is not None:
            mods.extend(self.get_text(child, source) for child in declarator.children
                        if child.type in {'type_qualifier', 'virtual_specifier'})
        if any(
            child.type == 'virtual' or (child.type == 'virtual_specifier' and self.get_text(child, source) == 'override')
            for child in func_node.children
        ):
            if pure_virtual:
                mods.append('abstract')
        return mods

    @property
    def const_node_types(self) -> set[str]:
        return {'field_declaration'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        if self._find_function_declarator(node) is not None:
            return None
        has_static = any(
            child.type == 'storage_class_specifier' and self.get_text(child, source) == 'static'
            for child in node.children
        )
        has_const = any(
            (child.type == 'type_qualifier' and self.get_text(child, source) in ('const', 'constexpr'))
            or child.type == 'constexpr'
            for child in node.children
        )
        if not (has_static and has_const):
            return None
        type_node = node.child_by_field_name('type')
        declarator = node.child_by_field_name('declarator')
        if type_node is None or declarator is None:
            return None
        return f'{self.get_text(type_node, source)} {self.get_text(declarator, source)}'.strip()

    def _is_constructor(self, func_node: Node, source: bytes) -> bool:
        """Recognize inline and qualified constructor names without resolving types."""
        if func_node.child_by_field_name('type') is not None:
            return False
        name = self.extract_name(func_node, source)
        if not name or name.startswith('~'):
            return False
        if '.' in name:
            owner, method = name.rsplit('.', 1)
            return method == owner.rsplit('.', 1)[-1]
        parent = func_node.parent
        owner = parent.parent if parent is not None else None
        if owner is None or owner.type not in _CPP_CONTAINER_KINDS:
            return False
        return name == super().extract_name(owner, source)

    def format_constants(self, node: Node, source: bytes) -> list[str]:
        """Render every immutable member declared in the same field statement."""
        if not self.format_const(node, source):
            return []
        return [f'{member.type_name} {member.name}'.strip() for member in self.parse_attributes(node, source)]
