"""Ruby-specific Tree-sitter extraction behavior."""

from dataclasses import replace

from tree_sitter import Node
import tree_sitter_ruby as tsruby

from ..models import MemberDeclaration
from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


class RubyStyle(LanguageStyle):
    """Render singleton methods with a receiver instead of a static keyword."""

    def signature(self, member: MemberDeclaration, diagram: bool = False) -> str:
        """Keep diagram static markers while writing singleton receivers in text."""
        if not diagram and "static" in member.modifiers:
            member = replace(member, name="self." + member.name,
                             modifiers=tuple(modifier for modifier in member.modifiers if modifier != "static"))
        return super().signature(member, diagram)


class RubyHandler(LanguageHandler):
    """Handles .rb: classes, modules, methods, singleton methods, and constants."""

    EXTENSIONS = ('rb',)

    INSTANCE_FIELD_PATTERN = '@[\\w$]+'

    LITERAL_IMPORT_PATTERN = '\\s*(?:require_relative|require)\\s*(?:\\(\\s*)?["\']([^"\']+)["\']\\s*\\)?\\s*'

    STYLE = RubyStyle(
        "ruby", "def ",
        bases_pattern=" < {bases}", comment_prefix="#", constant_prefix="",
        source_language='rb',
    )

    _constructor_names = {'initialize'}

    def __init__(self) -> None:
        super().__init__(
            'rb',
            tsruby.language,
            {'class', 'module'},
            {'method', 'singleton_method'},
        )

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return 'module' if node.type == 'module' else 'class'

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        superclass = class_node.child_by_field_name('superclass')
        if superclass is None:
            return []
        return [self.get_text(child, source) for child in superclass.named_children]

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        if func_node.type == 'singleton_method':
            return 'public'
        prev = func_node.prev_sibling
        while prev is not None:
            if prev.type == 'identifier':
                text = self.get_text(prev, source).strip()
                if text in ('private', 'protected', 'public'):
                    return text
            prev = prev.prev_sibling
        return 'public'

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        if func_node.type == 'singleton_method':
            return ['static']
        return []

    def get_attribute_visibility(self, node: Node, name: str, source: bytes) -> str:
        """Read literal constant access declarations in the same lexical body."""
        visibility = 'public'
        if node.parent is None:
            return visibility
        for sibling in node.parent.named_children:
            method = sibling.child_by_field_name('method')
            arguments = sibling.child_by_field_name('arguments')
            if method is None or arguments is None or sibling.child_by_field_name('receiver') is not None:
                continue
            target = self.get_text(method, source)
            if target not in {'private_constant', 'public_constant'}:
                continue
            if any(argument.type == 'simple_symbol' and self.get_text(argument, source) == ':' + name
                   for argument in arguments.named_children):
                visibility = 'private' if target == 'private_constant' else 'public'
        return visibility

    @property
    def const_node_types(self) -> set[str]:
        return {'assignment'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        left = node.child_by_field_name('left')
        if left is None or left.type != 'constant':
            return None
        return self.get_text(left, source)

    def get_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Read require calls with literal module arguments only."""
        if node.type in self._CALLS:
            return self._literal_import_bindings(node, source)
        return []

    def creation(self, node: Node, source: bytes) -> tuple[str, bool]:
        """Recognize Ruby constructor calls through their explicit new receiver."""
        if node.type in self._CALLS:
            method = self.field(node, 'method')
            receiver = self.field(node, 'receiver')
            if method is not None and receiver is not None and self.get_text(method, source) == 'new':
                return self.get_text(receiver, source), True
        return super().creation(node, source)
