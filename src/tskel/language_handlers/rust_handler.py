"""Rust-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_rust as tsrust

from ..models import MemberDeclaration
from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


_RUST_CONTAINER_KINDS: dict[str, str] = {
    'struct_item': 'struct',
    'enum_item': 'enum',
    'trait_item': 'trait',
}


class RustHandler(LanguageHandler):
    """Handles .rs: structs, enums, traits, functions, and owner-qualified impl methods."""

    EXTENSIONS = ('rs',)

    STYLE = LanguageStyle(
        "rust", "fn ",
        return_pattern=" -> {type}", public_keyword="pub",
        source_language='rs',
    )

    _import_types = {'use_declaration'}
    _export_types = {'use_declaration'}

    def __init__(self) -> None:
        super().__init__(
            'rs',
            tsrust.language,
            set(_RUST_CONTAINER_KINDS),
            {'function_item', 'function_signature_item'},
        )

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return _RUST_CONTAINER_KINDS.get(node.type, 'class')

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        bounds = class_node.child_by_field_name('bounds')
        return [self.get_text(child, source) for child in bounds.named_children] if bounds is not None else []

    def get_inheritance_types(self, node: Node, source: bytes) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Expose explicit impl targets separately from a trait's own supertraits."""
        if node.type == 'impl_item':
            trait = node.child_by_field_name('trait')
            return (), (self.get_text(trait, source),) if trait is not None else ()
        return super().get_inheritance_types(node, source)

    def _is_receiver_parameter(self, node: Node, name: str) -> bool:
        return node.type == 'self_parameter'

    def is_external_method(self, node: Node) -> bool:
        return self._enclosing_impl_node(node) is not None

    def extract_name(self, node: Node, source: bytes) -> str | None:
        if node.type == 'impl_item':
            owner = node.child_by_field_name('type')
            return self.get_text(owner, source) if owner is not None else None
        name = super().extract_name(node, source)
        if not name or node.type not in self._function_types | self.const_node_types:
            return name
        impl_node = self._enclosing_impl_node(node)
        if impl_node is None:
            return name
        type_node = impl_node.child_by_field_name('type')
        if type_node is None:
            return name
        return f'{self.get_text(type_node, source)}.{name}'

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        if func_node.type == 'function_signature_item':
            return 'public'
        parent = func_node.parent
        owner = parent.parent if parent is not None else None
        if owner is not None and owner.type == 'trait_item':
            return 'public'
        impl_node = self._enclosing_impl_node(func_node)
        if impl_node is not None and impl_node.child_by_field_name('trait') is not None:
            return 'public'
        visibility = self.find_child_by_type(func_node, 'visibility_modifier')
        if visibility is not None:
            return 'public' if self.get_text(visibility, source) == 'pub' else 'internal'
        return 'private'

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        modifiers = self.find_child_by_type(func_node, 'function_modifiers')
        return [child.type for child in modifiers.children
                if child.type in {'async', 'unsafe', 'const'}] if modifiers is not None else []

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        rt = func_node.child_by_field_name('return_type')
        return f' -> {self.get_text(rt, source)}' if rt else ''

    @property
    def const_node_types(self) -> set[str]:
        return {'const_item'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        name_node = node.child_by_field_name('name')
        if name_node is None:
            return None
        type_node = node.child_by_field_name('type')
        name = self.extract_name(node, source)
        if type_node is not None:
            return f'{name}: {self.get_text(type_node, source)}'
        return name

    def _parse_attribute(self, node: Node, declaration: Node, name: str, source: bytes) -> MemberDeclaration:
        """Qualify associated constants consistently with methods in the same impl."""
        name = self.extract_name(node, source) or name
        return super()._parse_attribute(node, declaration, name, source)

    def _enclosing_impl_node(self, node: Node) -> Node | None:
        parent = node.parent
        owner = parent.parent if parent is not None else None
        if owner is not None and owner.type == 'impl_item':
            return owner
        return None

    def get_export_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Only public use declarations export names from the current module."""
        if not any(child.type == "visibility_modifier" for child in node.named_children):
            return []
        return super().get_export_bindings(node, source)
