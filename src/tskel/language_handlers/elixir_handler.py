"""Elixir-specific Tree-sitter extraction behavior."""

import re

from tree_sitter import Node
import tree_sitter_elixir as tselixir

from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


_ELIXIR_FUNCTION_TARGETS = {'def', 'defp', 'defmacro', 'defmacrop'}


class ElixirHandler(LanguageHandler):
    """Handles .ex: defmodule containers and def/defp/defmacro function definitions."""

    EXTENSIONS = ('ex',)

    STYLE = LanguageStyle(
        "elixir", "def ",
        comment_prefix="#", container_names=(("module", "defmodule"),),
        source_language='ex',
    )

    supports_class_relations = False

    def __init__(self) -> None:
        super().__init__(
            'ex',
            tselixir.language,
            {'call'},
            {'call'},
        )

    def is_class_node(self, node: Node) -> bool:
        return node.type == 'call' and self._target_name(node) == 'defmodule'

    def is_function_node(self, node: Node) -> bool:
        return node.type == 'call' and self._target_name(node) in _ELIXIR_FUNCTION_TARGETS

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return 'module'

    def extract_name(self, node: Node, source: bytes) -> str | None:
        target = self._target_name(node)
        args = self.find_child_by_type(node, 'arguments')
        if args is None or not args.named_children:
            return None
        if target == 'defmodule':
            return self.get_text(args.named_children[0], source).strip()
        if target in _ELIXIR_FUNCTION_TARGETS:
            head = self._unwrap_function_head(args.named_children[0])
            if head.type == 'call':
                head_target = head.child_by_field_name('target')
                return self.get_text(head_target, source).strip() if head_target is not None else None
            if head.type == 'identifier':
                return self.get_text(head, source).strip()
        return None

    def _get_params_node(self, func_node: Node) -> Node | None:
        args = self.find_child_by_type(func_node, 'arguments')
        if args is None or not args.named_children:
            return None
        head = self._unwrap_function_head(args.named_children[0])
        if head.type == 'call':
            return self.find_child_by_type(head, 'arguments')
        return None

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        target = self._target_name(func_node)
        if target in ('defp', 'defmacrop'):
            return 'private'
        return 'public'

    def get_function_keyword(self, node: Node, source: bytes) -> str:
        return self._target_name(node) or ''

    def _declaration_header_end(self, node: Node) -> int:
        """End at the declaration argument before block or inline do syntax."""
        arguments = self.find_child_by_type(node, "arguments")
        if arguments is not None and arguments.named_children:
            return arguments.named_children[0].end_byte
        return node.end_byte

    def get_docstring_content_node(self, node: Node) -> Node | None:
        if self.is_class_node(node):
            do_block = self.find_child_by_type(node, 'do_block')
            if do_block is None:
                return None
            for child in do_block.named_children:
                doc_node = self._extract_doc_attribute(child, 'moduledoc')
                if doc_node is not None:
                    return doc_node
            return None
        if self.is_function_node(node):
            prev = node.prev_sibling
            while prev is not None:
                if prev.type in self.comment_node_types:
                    prev = prev.prev_sibling
                    continue
                doc_node = self._extract_doc_attribute(prev, 'doc')
                if doc_node is not None:
                    return doc_node
                break
        return None

    def _extract_doc_attribute(self, node: Node, attr_name: str) -> Node | None:
        if node.type != 'unary_operator':
            return None
        operand = node.child_by_field_name('operand')
        if operand is None or operand.type != 'call':
            return None
        if self._target_name(operand) != attr_name:
            return None
        args = self.find_child_by_type(operand, 'arguments')
        string_node = self.find_child_by_type(args, 'string') if args is not None else None
        if string_node is None:
            return None
        return self.find_child_by_type(string_node, 'quoted_content')

    def _unwrap_function_head(self, node: Node) -> Node:
        current = node
        while current.type == 'binary_operator':
            left = current.child_by_field_name('left')
            if left is None:
                break
            current = left
        return current

    def _target_name(self, node: Node) -> str | None:
        target = node.child_by_field_name('target')
        if target is None or target.text is None:
            return None
        return target.text.decode('utf-8', errors='replace')

    def get_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Read literal module aliases without evaluating call arguments."""
        if node.type not in self._CALLS:
            return []
        return self._module_import_bindings(node, source)

    def _module_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Read literal Elixir module aliases without evaluating call arguments."""
        text = self.get_text(node, source)
        match = re.fullmatch('\\s*(?:alias|import|use|require)\\s+([A-Z][\\w.]*)\\s*', text)
        if match is None:
            return []
        return [('', '', match.group(1))]
