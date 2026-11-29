"""JavaScript-specific Tree-sitter extraction behavior."""

from dataclasses import replace
import re

from tree_sitter import Node
import tree_sitter_javascript as tsjavascript

from ..models import ParameterDeclaration
from .ecmascript_handler import EcmaScriptHandler, JavaScriptStyle


_JSDOC_PARAM_RE = re.compile(r'@param\s+\{([^}]+)\}\s+(\w+)')

_JSDOC_RETURN_RE = re.compile(r'@returns?\s+\{([^}]+)\}')


class JavaScriptHandler(EcmaScriptHandler):
    """Handles .js: infers types from JSDoc @param / @returns annotations."""

    EXTENSIONS = ('js', 'jsx')

    STYLE = JavaScriptStyle(
        "javascript", "function ",
        bases_pattern=" extends {bases}", member_indent=1, constructor_keyword="", constant_prefix="static ",
        source_language='js',
    )


    def __init__(self) -> None:
        super().__init__(
            'js',
            tsjavascript.language,
            {'class_declaration'},
            {'function_declaration', 'method_definition'},
            extensions=self.EXTENSIONS,
        )


    def _preceding_jsdoc(self, node: Node, source: bytes) -> str | None:
        """Return the JSDoc comment text immediately before node, or None."""
        anchor = self.get_comment_anchor_node(node)
        prev = anchor.prev_sibling
        while prev is not None:
            if prev.type == 'comment':
                text = self.get_text(prev, source)
                return text if text.startswith('/**') else None
            if prev.is_named:
                break
            prev = prev.prev_sibling
        return None


    def get_visibility(self, func_node: Node, source: bytes) -> str:
        """Retain JavaScript private names in normalized signatures and diagrams."""
        return 'private' if self.has_child_type(func_node, 'private_property_identifier') else 'public'


    @property
    def const_node_types(self) -> set[str]:
        return {'field_definition'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        if not self.has_child_type(node, 'static'):
            return None
        name_node = node.child_by_field_name('property')
        name = self.get_text(name_node, source) if name_node is not None else ''
        return name if name.lstrip('#').isupper() else None

    def _parse_parameters(self, node: Node, source: bytes) -> tuple[ParameterDeclaration, ...]:
        """Attach JSDoc types to the shared parameter values for every output style."""
        parameters = super()._parse_parameters(node, source)
        jsdoc = self._preceding_jsdoc(node, source) or ''
        types = {match.group(2): match.group(1) for match in _JSDOC_PARAM_RE.finditer(jsdoc)}
        return tuple(self._jsdoc_parameter(parameter, types.get(parameter.name, '')) for parameter in parameters)

    def _jsdoc_parameter(self, parameter: ParameterDeclaration, type_name: str) -> ParameterDeclaration:
        """Keep default expressions while adding an explicitly documented type."""
        if not type_name:
            return parameter
        text = f'{parameter.name}: {type_name}'
        if parameter.default_value:
            text += ' = ' + parameter.default_value
        return replace(parameter, type_name=type_name, source=text)

    def get_return_type_text(self, node: Node, source: bytes) -> str:
        """Read the declared JSDoc return type without a rendering separator."""
        match = _JSDOC_RETURN_RE.search(self._preceding_jsdoc(node, source) or '')
        return match.group(1) if match else ''

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        type_name = self.get_return_type_text(func_node, source)
        return ': ' + type_name if type_name else ''
