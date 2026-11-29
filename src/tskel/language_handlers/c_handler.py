"""C-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_c as tsc

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


_C_CONTAINER_KINDS: dict[str, str] = {
    'struct_specifier': 'struct',
    'union_specifier': 'union',
    'enum_specifier': 'enum',
}


class CHandler(LanguageHandler):
    """Handles .c and .h: function definitions and struct/union/enum containers."""

    EXTENSIONS = ('c', 'h')

    STYLE = LanguageStyle(
        "c",
        parameter_pattern="{type} {name}", return_pattern="{type} ", return_first=True,
        source_language='c',
    )

    _import_types = {'preproc_include'}
    supports_class_relations = False

    def __init__(
        self,
        extension: str = 'c',
        language_fn=tsc.language,
        class_types: set[str] | None = None,
        function_types: set[str] | None = None,
        extensions: tuple[str, ...] | None = None,
        discovery_extensions: tuple[str, ...] | None = None,
    ) -> None:
        super().__init__(
            extension,
            language_fn,
            class_types if class_types is not None else set(_C_CONTAINER_KINDS),
            function_types if function_types is not None else {'function_definition'},
            extensions=extensions,
            discovery_extensions=discovery_extensions,
        )

    def is_class_node(self, node: Node) -> bool:
        return node.type in self._class_types and node.child_by_field_name('body') is not None

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return _C_CONTAINER_KINDS.get(node.type, 'class')

    def extract_name(self, node: Node, source: bytes) -> str | None:
        if node.type in self._class_types:
            return super().extract_name(node, source)
        func_declarator = self._find_function_declarator(node)
        if func_declarator is None:
            return None
        declarator = func_declarator.child_by_field_name('declarator')
        if declarator is None:
            return None
        return self._format_declarator_name(declarator, source)

    def _format_declarator_name(self, declarator: Node, source: bytes) -> str:
        return self.get_text(declarator, source).strip()

    def _get_params_node(self, func_node: Node) -> Node | None:
        func_declarator = self._find_function_declarator(func_node)
        if func_declarator is None:
            return None
        return func_declarator.child_by_field_name('parameters')

    def _build_params(self, func_node: Node, params_node: Node, source: bytes) -> str:
        parts = [
            self.get_text(child, source).strip()
            for child in params_node.named_children
            if child.type != 'comment'
        ]
        if parts == ['void']:
            return '()'
        return '(' + ', '.join(parts) + ')'

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        type_name = self.get_return_type_text(func_node, source)
        return f': {type_name}' if type_name else ''

    def get_return_type_text(self, func_node: Node, source: bytes) -> str:
        """Include qualifiers and pointer/reference declarators in the detached type."""
        type_node = func_node.child_by_field_name('type')
        if type_node is None:
            return ''
        qualifiers = [
            self.get_text(child, source)
            for child in func_node.children
            if child.type == 'type_qualifier' and child.end_byte <= type_node.start_byte
        ]
        stars = self._pointer_prefix(func_node.child_by_field_name('declarator'))
        prefix = ' '.join(qualifiers)
        base_type = self.get_text(type_node, source).strip()
        full_type = f'{prefix} {base_type}{stars}'.strip() if prefix else f'{base_type}{stars}'
        return full_type

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        return [self.get_text(child, source) for child in func_node.children
                if child.type == 'storage_class_specifier' and self.get_text(child, source) in {'static', 'inline'}]

    def _find_function_declarator(self, node: Node) -> Node | None:
        current = node.child_by_field_name('declarator')
        while current is not None:
            if current.type == 'function_declarator':
                return current
            current = current.child_by_field_name('declarator')
        return None

    def _pointer_prefix(self, declarator: Node | None) -> str:
        stars: list[str] = []
        current = declarator
        while current is not None and current.type != 'function_declarator':
            if current.type == 'pointer_declarator':
                stars.append('*')
            elif current.type == 'reference_declarator':
                stars.append('&')
            current = current.child_by_field_name('declarator')
        return ''.join(stars)
