"""Shared ECMAScript declaration bindings for JavaScript and TypeScript."""

import re

from tree_sitter import Node

from ..models import MemberDeclaration
from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


class JavaScriptStyle(LanguageStyle):
    """Render function keywords only for free functions in JavaScript-family outlines."""

    def _function_prefix(self, member: MemberDeclaration) -> str:
        if member.is_method and not member.is_constructor:
            return ""
        return super()._function_prefix(member)


class EcmaScriptHandler(LanguageHandler):
    """Interpret module binding syntax shared by ECMAScript grammar variants."""

    INSTANCE_FIELD_PATTERN = 'this\\.[\\w$]+'

    SIMPLE_MEMBER_OFFSET = -1
    _import_types = {'import_statement'}
    _export_types = {'export_statement'}

    def get_comment_anchor_node(self, node: Node) -> Node:
        """Attach declaration comments preceding their export wrapper."""
        return node.parent if node.parent is not None and node.parent.type == 'export_statement' else node

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        return [child.type for child in func_node.children if child.type in {'static', 'async', 'get', 'set'}]

    def identifier(self, node: Node | None, source: bytes) -> str:
        """Keep the private-name marker when reading field and member bindings."""
        if node is not None and node.type == 'private_property_identifier':
            return self.get_text(node, source)
        return super().identifier(node, source)

    def _is_constructor(self, node: Node, source: bytes) -> bool:
        """Distinguish class constructors from free functions with the same name."""
        return (node.type == 'method_definition' and node.parent is not None
                and node.parent.type == 'class_body' and not self.has_child_type(node, 'static')
                and self.extract_name(node, source) == 'constructor')

    def get_export_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Read exported names only from ECMAScript export declarations."""
        return self._explicit_exports(node, source) if node.type in self._export_types else []

    def _read_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Collect named, default, namespace, and side-effect module imports."""
        text = self.get_text(node, source)
        bindings: list[tuple[str, str, str]] = []
        module = re.search('["\']([^"\']+)["\']', text)
        if module is not None:
            name = module.group(1)
            specs = [n for n in self.descendants(node) if n.type == 'import_specifier']
            for spec in specs:
                original = self.field(spec, 'name')
                alias = self.field(spec, 'alias') or original
                if original is not None and alias is not None:
                    bindings.append((self.get_text(original, source), self.get_text(alias, source), name))
            clause = next((n for n in node.named_children if n.type == 'import_clause'), None)
            if clause is not None:
                for child in clause.named_children:
                    if child.type == 'identifier':
                        bindings.append(('default', self.get_text(child, source), name))
                    elif child.type == 'namespace_import':
                        alias = next((n for n in child.named_children if n.type == 'identifier'), None)
                        if alias is not None:
                            bindings.append(('*', self.get_text(alias, source), name))
            if not bindings:
                bindings.append(('', '', name))
        return bindings

    def _explicit_exports(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Collect explicit exported names and aliases without copying initializer bodies."""
        text = self.get_text(node, source)
        bindings: list[tuple[str, str, str]] = []
        declaration = self.field(node, 'declaration')
        name = self.field(declaration, 'name') if declaration is not None else None
        value = self.field(node, 'value')
        target = self.get_text(name, source) if name else self.identifier(value, source)
        target = target or ('default' if re.match('export\\s+default\\b', text) else '*')
        module_node = self.field(node, 'source')
        module = self.get_text(module_node, source).strip('"\'') if module_node else ''
        specs = [n for n in self.descendants(node) if n.type == 'export_specifier']
        if specs:
            return self._export_specifiers(specs, source, module)
        elif declaration is not None and declaration.type in {'lexical_declaration', 'variable_declaration'}:
            for declarator in declaration.named_children:
                name_node = self.field(declarator, 'name')
                if name_node is not None:
                    binding = self.get_text(name_node, source)
                    bindings.append((binding, binding, ''))
        else:
            bindings.append((target, 'default' if re.match('export\\s+default\\b', text) else target, module))
        return bindings

    def _export_specifiers(self, specs: list[Node], source: bytes, module: str) -> list[tuple[str, str, str]]:
        """Read explicitly exported original names and aliases."""
        bindings: list[tuple[str, str, str]] = []
        for spec in specs:
            original = self.field(spec, 'name')
            alias = self.field(spec, 'alias') or original
            if original is not None and alias is not None:
                bindings.append((self.get_text(original, source), self.get_text(alias, source), module))
        return bindings
