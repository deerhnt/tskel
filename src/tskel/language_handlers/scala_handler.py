"""Scala-specific Tree-sitter extraction behavior."""

from dataclasses import replace

from tree_sitter import Node
import tree_sitter_scala as tsscala

from ..models import MemberDeclaration, ParameterDeclaration
from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


_SCALA_CONTAINER_KINDS: dict[str, str] = {
    'class_definition': 'class',
    'object_definition': 'object',
    'trait_definition': 'trait',
    'enum_definition': 'enum',
}


class ScalaHandler(LanguageHandler):
    """Handles .scala: classes, objects, traits, enums, functions, constructors, and constants."""

    EXTENSIONS = ('scala',)

    INSTANCE_FIELD_PATTERN = 'this\\.[\\w$]+'

    STYLE = LanguageStyle(
        "scala", "def ",
        bases_pattern=" extends {bases}", constant_prefix="val ",
        source_language='scala',
        bases_separator=' with ',
    )

    _import_types = {'import_declaration'}
    _export_types = {'export_declaration'}

    _constructor_names = {'this'}

    def __init__(self) -> None:
        super().__init__(
            'scala',
            tsscala.language,
            set(_SCALA_CONTAINER_KINDS),
            {'function_definition', 'function_declaration'},
        )

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return _SCALA_CONTAINER_KINDS.get(node.type, 'class')

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        extend_clause = class_node.child_by_field_name('extend')
        if extend_clause is None:
            return []
        return [
            self.get_text(child, source)
            for child in extend_clause.named_children
            if child.type != 'arguments'
        ]

    def _modifier_tokens(self, node: Node, source: bytes) -> list[str]:
        modifiers = self.find_child_by_type(node, 'modifiers')
        if modifiers is None:
            return []
        return [self.get_text(child, source).strip() for child in modifiers.children]

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        for token in self._modifier_tokens(func_node, source):
            if token.startswith('private'):
                return 'private'
            if token.startswith('protected'):
                return 'protected'
        return 'public'

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        mods = self._modifier_tokens(func_node, source)
        result = [m for m in mods if m in {'abstract', 'override', 'final'}]
        if func_node.type == 'function_declaration' and 'abstract' not in result:
            result.insert(0, 'abstract')
        return result

    def parse_function(self, node: Node, source: bytes) -> MemberDeclaration | None:
        """Retain curried parameter groups as one complex source binding."""
        member = super().parse_function(node, source)
        groups = node.children_by_field_name('parameters')
        if member is None or len(groups) < 2:
            return member
        parameters = source[groups[0].start_byte + 1:groups[-1].end_byte - 1].decode('utf-8')
        return replace(member, parameters=(parameters,),
                       parameter_declarations=(ParameterDeclaration('', source=parameters),))

    def _build_params(self, func_node: Node, params_node: Node, source: bytes) -> str:
        """Keep every source parameter group in the normalized outline."""
        groups = func_node.children_by_field_name('parameters')
        return ''.join(self.get_text(group, source) for group in groups)

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        rt = func_node.child_by_field_name('return_type')
        return f': {self.get_text(rt, source)}' if rt else ''

    @property
    def const_node_types(self) -> set[str]:
        return {'val_definition'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        pattern = node.child_by_field_name('pattern')
        if pattern is None:
            return None
        name = self.get_text(pattern, source).strip()
        if not name.isupper():
            return None
        type_node = node.child_by_field_name('type')
        if type_node is not None:
            return f'{name}: {self.get_text(type_node, source)}'
        return name

    def assignment(self, node: Node) -> tuple[Node | None, Node | None]:
        """Read the final initializer child when this grammar has no value field."""
        left, right = super().assignment(node)
        if right is None and node.type == 'val_definition' and node.named_children:
            right = node.named_children[-1]
        return left, right
