"""Grammar configuration and declaration assembly for language adapters."""

from abc import ABC, abstractmethod
from dataclasses import replace
from importlib import import_module
from types import ModuleType
from typing import ClassVar

from tree_sitter import Language, Parser, Node
from ..models import MemberDeclaration, ParameterDeclaration
from ..language_parser.language_styles import LanguageStyle
from ..language_parser.language_syntax import LanguageSyntax


class LanguageHandler(LanguageSyntax, ABC):
    """Assemble declarations using configured grammar data and inherited syntax hooks.

    Concrete handlers configure their parser and override language-specific
    hooks without duplicating declaration assembly.
    """

    STYLE: ClassVar[LanguageStyle]
    EXTENSIONS: ClassVar[tuple[str, ...]] = ()
    GRAMMAR_MODULE: ClassVar[str]
    GRAMMAR_FUNCTION: ClassVar[str] = "language"
    OPTIONAL_GRAMMAR: ClassVar[bool] = False
    SIMPLE_MEMBER_OFFSET: ClassVar[int] = 0
    missing_grammar: str | None = None

    supports_class_relations: ClassVar[bool] = True

    _constructor_names: ClassVar[set[str]] = set()
    _constructor_node_types: ClassVar[set[str]] = set()
    _public_visibility_omitting_decorators: ClassVar[set[str]] = set()

    @abstractmethod
    def __init__(
        self,
        extension: str,
        class_types: set[str],
        function_types: set[str],
        extensions: tuple[str, ...] | None = None,
        discovery_extensions: tuple[str, ...] | None = None,
    ) -> None:
        """Initialize shared parser and syntax configuration for a handler."""
        self._extension = extension
        self._extensions = extensions if extensions is not None else (self.EXTENSIONS or (extension,))
        self._discovery_extensions = (
            discovery_extensions if discovery_extensions is not None else self._extensions
        )
        self._class_types = set(class_types)
        self._function_types = set(function_types)
        language = self._load_language(self.GRAMMAR_MODULE, self.GRAMMAR_FUNCTION)
        if language is None:
            self._parser = None
            self._comment_types = set()
            return
        self._parser = Parser(language)
        self._comment_types = self._discover_comment_node_types(language)

    def _import_grammar(self, module_name: str) -> ModuleType | None:
        """Import a grammar binding, recording missing_grammar when optional."""
        try:
            return import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name != module_name or not self.OPTIONAL_GRAMMAR:
                raise
            self.missing_grammar = module_name.replace("_", "-")
            return None

    def _load_language(self, module_name: str, function_name: str = "language") -> Language | None:
        """Import the requested grammar binding and construct its language."""
        module = self._import_grammar(module_name)
        if module is None:
            return None
        return Language(getattr(module, function_name)())


    @property
    def extension(self) -> str:
        """Language identifier without leading dot, e.g. 'py'."""
        return self._extension

    @property
    def extensions(self) -> tuple[str, ...]:
        """All default language extensions without leading dots."""
        return self._extensions

    @property
    def file_extension(self) -> str:
        """File extension with leading dot for file matching, e.g. '.py'."""
        return '.' + self._extension

    @property
    def file_extensions(self) -> tuple[str, ...]:
        """All default file extensions with leading dots."""
        return tuple('.' + ext for ext in self._extensions)

    @property
    def discovery_file_extensions(self) -> tuple[str, ...]:
        """File extensions eligible during directory discovery for this handler."""
        return tuple('.' + ext for ext in self._discovery_extensions)

    @property
    def class_node_types(self) -> set[str]:
        return self._class_types

    @property
    def function_node_types(self) -> set[str]:
        return self._function_types

    def is_class_node(self, node: Node) -> bool:
        """Return whether node is a container definition to emit."""
        return node.type in self._class_types

    def is_function_node(self, node: Node) -> bool:
        """Return whether node is a function or method definition to emit."""
        return node.type in self._function_types

    def is_external_method(self, node: Node) -> bool:
        """Return whether node is an external receiver/impl/extension method."""
        return False

    def get_container_kind(self, node: Node, source: bytes) -> str:
        """Return the container keyword for header rendering."""
        return 'class'

    def get_structure_kind(self, node: Node, source: bytes) -> str:
        """Identify diagram containers without changing simple-style text container names."""
        if not self.is_class_node(node) and node.type not in {"enum_declaration", "enum_specifier"}:
            return ""
        kind = self.get_container_kind(node, source)
        if kind in {"module", "union", "type"}:
            return ""
        if kind in {"struct", "enum", "interface"}:
            return kind
        if kind in {"trait", "protocol"}:
            return "interface"
        for marker, kind in (("interface", "interface"), ("protocol", "interface"),
                             ("trait", "interface"), ("enum", "enum"), ("struct", "struct")):
            if marker in node.type:
                return kind
        return "class"

    def get_native_container_kind(self, node: Node, source: bytes) -> str:
        """Preserve source container kinds independently of the simple-style header."""
        kind = self.get_container_kind(node, source)
        return self.get_structure_kind(node, source) if kind == "class" else kind

    def get_inheritance_types(self, node: Node, source: bytes) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Return separate base-class and implemented-interface source types."""
        return tuple(self.get_superclasses(node, source)), ()


    def parse_function(self, node: Node, source: bytes) -> MemberDeclaration | None:
        """Detach signature parts without deciding their output syntax."""
        name = self.extract_name(node, source)
        if not name:
            return None
        modifiers = self.get_method_modifiers(node, source)
        if node.parent is not None and node.parent.type == self.decorated_definition_type:
            modifiers.extend(self.get_decorators(node.parent, source))
        parameters = self._parse_parameters(node, source)
        return MemberDeclaration(
            name, tuple(parameter.source for parameter in parameters),
            self.get_return_type_text(node, source),
            self.get_structure_visibility(node, source), tuple(modifiers), "property" in modifiers,
            parameter_declarations=parameters, language=self.extension,
            is_constructor=self._is_constructor(node, source),
            declaration_keyword=self.get_function_keyword(node, source),
        )

    def get_function_keyword(self, node: Node, source: bytes) -> str:
        """Return a source keyword when it carries declaration semantics beyond a function."""
        return ""

    def get_return_type_text(self, node: Node, source: bytes) -> str:
        """Return the semantic source type without a presentation separator."""
        return self._annotation_text(self.get_return_type_node(node), source)

    def _parse_parameters(self, node: Node, source: bytes) -> tuple[ParameterDeclaration, ...]:
        """Group direct parameter tokens so sibling defaults and variadics stay attached."""
        container = self._get_params_node(node)
        if container is None:
            return ()
        groups: list[list[Node]] = [[]]
        parameter_nodes = {parameter.id for parameter in self.get_parameter_nodes(node)}
        active = container is not node
        for child in container.children:
            if child.type == '(':
                active = True
                continue
            if child.type == ')':
                break
            if not active or child.type in self.comment_node_types:
                continue
            if child.type == ',':
                groups.append([])
            else:
                groups[-1].append(child)
        parameters: list[ParameterDeclaration] = []
        for group in groups:
            if not group:
                continue
            primary = next((child for child in group if child.id in parameter_nodes), group[0])
            primary = self._parameter_group_node(container, group, primary)
            parameter = self._parse_parameter(primary, source)
            text = source[group[0].start_byte:group[-1].end_byte].decode('utf-8')
            equals = next((index for index, child in enumerate(group) if child.type == '='), None)
            default = parameter.default_value
            if equals is not None and equals + 1 < len(group):
                default = source[group[equals + 1].start_byte:group[-1].end_byte].decode('utf-8')
            parameters.append(replace(parameter, source=text, default_value=default))
        return tuple(parameters)


    def _parameter_group_node(self, container: Node, group: list[Node], primary: Node) -> Node:
        return primary


    def _parse_parameter(self, node: Node, source: bytes) -> ParameterDeclaration:
        """Read named fields, retaining complex bindings as source text."""
        binding = self.field(node, "name", "pattern", "declarator", "left")
        if binding is None:
            binding = next((child for child in node.named_children
                            if child.type in {"identifier", "simple_identifier", "variable_name"}), None)
        if binding is None and node.type in {"identifier", "simple_identifier"}:
            binding = node
        name = self.get_text(binding, source) if binding is not None else ""
        type_node = node.child_by_field_name("type")
        if type_node is None:
            after_colon = False
            for child in node.children:
                if child.type == ":":
                    after_colon = True
                elif after_colon and child.is_named:
                    type_node = child
                    break
        default = self.field(node, "value", "default_value", "default", "right")
        receiver = self._is_receiver_parameter(node, name)
        return ParameterDeclaration(name, self._annotation_text(type_node, source),
                                    self.get_text(default, source) if default is not None else "",
                                    self.get_text(node, source), receiver)


    def parse_attributes(self, node: Node, source: bytes) -> list[MemberDeclaration]:
        """Read declared fields without descending into initializer expressions."""
        members: list[MemberDeclaration] = []
        seen: set[str] = set()
        pending = [node]
        while pending:
            candidate = pending.pop()
            if candidate.type in {"modifiers", "visibility_modifier"}:
                continue
            left, right = self.assignment(candidate)
            binding = left or self.field(candidate, "name", "pattern", "declarator", "property")
            if binding is None and candidate.type in {'identifier', 'field_identifier', 'property_identifier',
                                                       'private_property_identifier'}:
                binding = candidate
            if candidate.type in {"variable_declaration", "const_element"} and binding is None:
                binding = next((child for child in candidate.named_children if child.type in {"identifier", "name"}), None)
            name = self.identifier(binding, source) if binding is not None and binding.type != "modifiers" else ""
            if name and name not in seen:
                seen.add(name)
                members.append(self._parse_attribute(node, candidate, name, source))
            excluded = {child.id for child in (right, candidate.child_by_field_name("type"),
                                               candidate.child_by_field_name("value"),
                                               self.get_return_type_node(candidate)) if child is not None}
            excluded.update(child.id for field in ('value', 'default_value', 'right')
                            for child in candidate.children_by_field_name(field))
            pending.extend(child for child in reversed(candidate.named_children) if child.id not in excluded)
        return members

    def _parse_attribute(self, node: Node, declaration: Node, name: str, source: bytes) -> MemberDeclaration:
        modifiers = self.get_method_modifiers(node, source)
        constant = node.type in {"enum_constant", "enumerator", "enum_variant"}
        constant = constant or (node.type in self.const_node_types and bool(self.format_const(node, source)))
        if constant and "static" not in modifiers:
            modifiers.append("static")
        type_name = self._annotation_text(self.get_return_type_node(declaration), source)
        if not type_name and declaration.parent is not None and declaration.parent.type == 'variable_declaration':
            type_name = self._annotation_text(declaration.parent.child_by_field_name('type'), source)
        type_name = type_name or self._annotation_text(self.get_return_type_node(node), source)
        return MemberDeclaration(name, type_name=type_name, visibility=self.get_attribute_visibility(node, name, source),
                                 modifiers=tuple(modifiers), is_attribute=True, language=self.extension,
                                 start_byte=node.start_byte, end_byte=node.end_byte, is_constant=constant,
                                 line=node.start_point.row + 1,
                                 source=self.get_declaration_source(node, source))

    def get_declaration_source(self, node: Node, source: bytes) -> str:
        """Return the original declaration text up to its body, if present."""
        end = self._declaration_header_end(node)
        return source[node.start_byte:end].decode("utf-8", errors="replace").rstrip()

    def _declaration_header_end(self, node: Node) -> int:
        """Find the body of a declaration, including grammars without a body field."""
        body = self.field(node, "body", "accessors")
        if body is None:
            body = next((child for child in node.named_children if child.type in {
                "block", "class_body", "enum_class_body", "function_body", "accessor_list",
                "computed_property",
            }), None)
        return body.start_byte if body is not None else node.end_byte

    def get_comment_anchor_node(self, node: Node) -> Node:
        """Return the AST node whose preceding siblings hold leading comments."""
        return node

    def get_parser(self) -> Parser:
        if self._parser is None:
            raise RuntimeError(
                f"Grammar package is not installed. Install it with: pip install {self.missing_grammar}"
            )
        return self._parser

    @property
    def comment_node_types(self) -> set[str]:
        """Return AST node types recognized as source comments."""
        return set(self._comment_types)

    def _discover_comment_node_types(self, language: Language) -> set[str]:
        """Collect named node kinds ending with 'comment' from the grammar."""
        comment_types = {
            kind
            for index in range(language.node_kind_count)
            if language.node_kind_is_named(index)
            and (kind := language.node_kind_for_id(index)) is not None
            and kind.endswith('comment')
        }
        return comment_types or {'comment'}

    def get_docstring_content_node(self, node: Node) -> Node | None:
        """Return documentation content directly inside a module or definition."""
        return None

    # ------------------------------------------------------------------
    # Decorated-definition support (e.g. Python's decorated_definition)
    # ------------------------------------------------------------------

    @property
    def decorated_definition_type(self) -> str | None:
        """Node type that wraps decorated definitions; override in languages that use it."""
        return None

    def get_decorators(self, decorated_node: Node, source: bytes) -> list[str]:
        """Return modifier labels extracted from a decorated_definition node."""
        return []

    # ------------------------------------------------------------------
    # Method modifier / constructor helpers
    # ------------------------------------------------------------------

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        """Return extra modifier labels for a function node (e.g. ['static'], ['abstract'])."""
        return ['async'] if self.has_child_type(func_node, 'async') else []

    def _is_constructor(self, node: Node, source: bytes) -> bool:
        """Identify source constructors through each concrete grammar's conventions."""
        return (node.type in self._constructor_node_types
                or self.extract_name(node, source) in self._constructor_names)

    def is_trivial_constructor(self, func_node: Node, source: bytes) -> bool:
        """Return True for no-arg constructors that should be omitted from output."""
        return False

    # ------------------------------------------------------------------
    # Constant / field declarations
    # ------------------------------------------------------------------

    @property
    def const_node_types(self) -> set[str]:
        """Node types representing constant/field declarations to include in output."""
        return set()

    def format_const(self, node: Node, source: bytes) -> str | None:
        """Return formatted text for a constant/field declaration, or None to skip."""
        return None

    def format_constants(self, node: Node, source: bytes) -> list[str]:
        """Return normalized declarations for constants owned by one source node."""
        text = self.format_const(node, source)
        return [text] if text else []

    # ------------------------------------------------------------------
    # Entry-point detection (override only when needed)
    # ------------------------------------------------------------------

    def detect_entry_point(self, source: bytes) -> bool:
        """Return True when the file defines a recognised main entry point."""
        return False

    # ------------------------------------------------------------------
    # Signature building — template method, not overridden by subclasses
    # ------------------------------------------------------------------

    def build_func_signature(self, node: Node, source: bytes) -> str | None:
        """Build 'name(params)return_type' via template method.

        Delegates formatting details to _build_params and _build_return_type
        so the shared structure stays here and language differences stay small.
        """
        name = self.extract_name(node, source)
        if not name:
            return None
        params_node = self._get_params_node(node)
        params = self._build_params(node, params_node, source) if params_node else '()'
        ret = self._build_return_type(node, source)
        return f"{name}{params}{ret}"


    def _build_params(self, func_node: Node, params_node: Node, source: bytes) -> str:
        """Default: join named children as plain text. Override per language."""
        parts = [parameter.source for parameter in self._parse_parameters(func_node, source)]
        return '(' + ', '.join(parts) + ')'

    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        """Default: no return type annotation. Override per language."""
        return ''

    def get_visibility(self, func_node: Node, source: bytes) -> str:
        """Return 'public', 'protected', or 'private' for a function node."""
        return 'public'

    def get_structure_visibility(self, node: Node, source: bytes) -> str:
        """Retain semantic visibility separately from simple-style text modifier conventions."""
        return self.get_visibility(node, source)

    def get_attribute_visibility(self, node: Node, name: str, source: bytes) -> str:
        """Read field visibility using the declaration's source modifiers."""
        return self.get_structure_visibility(node, source)

    def is_public_method(self, func_node: Node, source: bytes) -> bool:
        """Return whether a class member has public visibility."""
        return self.get_visibility(func_node, source) == 'public'

    def get_visibility_modifier(
        self,
        func_node: Node,
        source: bytes,
        extra_modifiers: list[str],
    ) -> str | None:
        """Return a visibility label unless public visibility is implicit."""
        visibility = self.get_structure_visibility(func_node, source)
        if visibility == 'public' and self._should_omit_public_visibility(
            func_node,
            source,
            extra_modifiers,
        ):
            return None
        return visibility

    def _should_omit_public_visibility(
        self,
        func_node: Node,
        source: bytes,
        extra_modifiers: list[str],
    ) -> bool:
        return (
            self._is_constructor(func_node, source)
            or any(
                modifier in self._public_visibility_omitting_decorators
                for modifier in extra_modifiers
            )
        )

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        superclasses_node = class_node.child_by_field_name('superclasses')
        if superclasses_node:
            return [
                self.get_text(c, source)
                for c in superclasses_node.named_children
            ]

        for heritage in class_node.named_children:
            if heritage.type != 'class_heritage':
                continue
            clauses = heritage.named_children
            for clause in clauses:
                if clause.type == 'extends_clause':
                    return [self.get_text(c, source) for c in clause.named_children]
            if clauses and all(clause.type != 'implements_clause' for clause in clauses):
                return [self.get_text(clause, source) for clause in clauses]
        return []


__all__ = ['LanguageHandler']
