"""Python-specific Tree-sitter extraction behavior."""

from ast import literal_eval
import re

from tree_sitter import Node
import tree_sitter_python as tspython

from ..models import MemberDeclaration
from ..language_parser.language_styles import LanguageStyle
from .language_handler import LanguageHandler


_PY_ENTRY_RE = re.compile(r'if\s+__name__\s*==\s*["\']__main__["\']')

_PY_DECORATOR_LABELS: dict[str, str] = {
    'staticmethod': 'static',
    'abstractmethod': 'abstract',
    'classmethod': 'classmethod',
}

class PythonStyle(LanguageStyle):
    """Render Python decorators separately from the async declaration keyword."""

    def decorators(self, member: MemberDeclaration) -> list[str]:
        """Map semantic modifiers to decorator names, keeping async on the header."""
        return ["@" + {"static": "staticmethod", "abstract": "abstractmethod"}.get(modifier, modifier)
                for modifier in member.modifiers if modifier != "async"]

    def _modifiers(self, member: MemberDeclaration) -> str:
        return "async " if "async" in member.modifiers else ""


class PythonHandler(LanguageHandler):
    """Handles .py: PEP 3107 typed annotations, __main__ entry detection."""

    EXTENSIONS = ('py', 'py3')

    INSTANCE_FIELD_PATTERN = 'self\\.[\\w$]+'

    def _is_receiver_parameter(self, node: Node, name: str) -> bool:
        return name in {'self', 'cls'}

    STYLE = PythonStyle(
        "python", "def ",
        return_pattern=" -> {type}", declaration_suffix=":", bases_pattern="({bases})", comment_prefix="#",
        constant_prefix="",
        source_language='py',
    )

    _import_types = {'import_from_statement', 'future_import_statement', 'import_statement'}
    _constructor_calls = True

    _constructor_names = {'__init__'}
    _public_visibility_omitting_decorators = {'property'}

    def __init__(self) -> None:
        super().__init__(
            'py',
            tspython.language,
            {'class_definition'},
            {'function_definition'},
            extensions=self.EXTENSIONS,
        )

    def detect_entry_point(self, source: bytes) -> bool:
        return bool(_PY_ENTRY_RE.search(source.decode('utf-8', errors='replace')))

    def get_docstring_content_node(self, node: Node) -> Node | None:
        string_node = self._get_docstring_node(node)
        if string_node is None:
            return None
        return next(
            (child for child in string_node.children if child.type == 'string_content'),
            None,
        )

    def _get_docstring_node(self, node: Node) -> Node | None:
        """Return the first string literal when the first body statement is a docstring."""
        body = node.child_by_field_name('body')
        if body is None and node.type == 'module':
            body = node
        if body is None or not body.named_children:
            return None

        first_statement = next(
            (child for child in body.named_children if child.type not in self.comment_node_types),
            None,
        )
        if first_statement is None:
            return None
        if first_statement.type != 'expression_statement':
            return None
        return next(
            (child for child in first_statement.named_children if child.type == 'string'),
            None,
        )

    def _build_params(self, func_node: Node, params_node: Node, source: bytes) -> str:
        parts = []
        for child in params_node.named_children:
            if child.type == 'typed_parameter':
                param_name = child.children[0]
                type_node = child.child_by_field_name('type') or next(
                    (c for c in child.children if c.type == 'type'), None
                )
                name_text = self.get_text(param_name, source)
                type_text = self.get_text(type_node, source) if type_node else ''
                parts.append(f"{name_text}: {type_text}" if type_text else name_text)
            else:
                parts.append(self.get_text(child, source))
        return '(' + ', '.join(parts) + ')'

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        rt = func_node.child_by_field_name('return_type')
        return (' -> ' + self.get_text(rt, source)) if rt else ''

    @property
    def decorated_definition_type(self) -> str:
        return 'decorated_definition'

    def get_decorators(self, decorated_node: Node, source: bytes) -> list[str]:
        labels = []
        for child in decorated_node.children:
            if child.type == 'decorator':
                for dchild in child.children:
                    if dchild.type == 'identifier':
                        name = self.get_text(dchild, source)
                        labels.append(_PY_DECORATOR_LABELS.get(name, name))
                        break
        return labels

    def is_trivial_constructor(self, func_node: Node, source: bytes) -> bool:
        if self.extract_name(func_node, source) != '__init__':
            return False
        params_node = func_node.child_by_field_name('parameters')
        if not params_node:
            return True
        named = params_node.named_children
        if len(named) > 1 or (named and self.get_text(named[0], source) != 'self'):
            return False
        body = func_node.child_by_field_name('body')
        if body is None:
            return False
        docstring = self._get_docstring_node(func_node)
        return all(child.type in self.comment_node_types or child.type == 'pass_statement'
                   or (docstring is not None and child.id == docstring.parent.id)
                   for child in body.named_children)

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        return self._name_visibility(self.extract_name(func_node, source) or '')

    def get_attribute_visibility(self, node: Node, name: str, source: bytes) -> str:
        return self._name_visibility(name)

    def _name_visibility(self, name: str) -> str:
        if name.startswith('__') and name.endswith('__'):
            return 'public'
        if name.startswith('__'):
            return 'private'
        if name.startswith('_'):
            return 'protected'
        return 'public'

    @property
    def const_node_types(self) -> set[str]:
        return {'expression_statement'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        assignment = next((child for child in node.children if child.type == 'assignment'), None)
        if assignment is None:
            return None
        name_node = next((child for child in assignment.children if child.type == 'identifier'), None)
        type_node = next((child for child in assignment.children if child.type == 'type'), None)
        if name_node is None or type_node is None:
            return None
        name = self.get_text(name_node, source)
        if not name.isupper():
            return None
        return f'{name}: {self.get_text(type_node, source)}'

    def get_export_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Read literal top-level __all__ names without evaluating expressions."""
        if node.type == "assignment":
            return self._literal_exports(node, source)
        return []

    def _read_import_bindings(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Preserve Python module and from-import bindings with explicit aliases."""
        bindings: list[tuple[str, str, str]] = []
        module_node = self.field(node, 'module_name')
        module = self.get_text(module_node, source) if module_node else ''
        for child in node.named_children:
            if module_node is not None and child.id == module_node.id:
                continue
            original = self.field(child, 'name') or child
            alias = self.field(child, 'alias')
            target = self.get_text(original, source)
            binding = self.get_text(alias, source) if alias else target.split('.')[0]
            bindings.append((target if module else '', binding, module or target))
        return bindings

    def _literal_exports(self, node: Node, source: bytes) -> list[tuple[str, str, str]]:
        """Read only literal names from top-level Python export lists."""
        bindings: list[tuple[str, str, str]] = []
        left, right = self.assignment(node)
        parent = node.parent
        top_level = parent is not None and (parent.type == 'module' or (parent.type == 'expression_statement' and parent.parent is not None and (parent.parent.type == 'module')))
        if top_level and self.identifier(left, source) == '__all__' and (right is not None) and (right.type in {'list', 'tuple'}):
            for child in right.named_children:
                if child.type == 'string':
                    # Decode literal escapes only; computed values and f-strings are never evaluated.
                    try:
                        name = literal_eval(self.get_text(child, source))
                    except (ValueError, SyntaxError):
                        continue
                    if isinstance(name, str):
                        bindings.append((name, name, ''))
        return bindings
