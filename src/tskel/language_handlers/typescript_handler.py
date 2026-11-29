"""TypeScript-specific Tree-sitter extraction behavior."""

from tree_sitter import Node
import tree_sitter_typescript as tstypescript

from .ecmascript_handler import EcmaScriptHandler, JavaScriptStyle


class TypeScriptHandler(EcmaScriptHandler):
    """Handles .ts: TypeScript native type annotations via type_annotation nodes."""

    EXTENSIONS = ('ts',)

    STYLE = JavaScriptStyle(
        "typescript", "function ",
        bases_pattern=" extends {bases}", visibility=True, member_indent=1, constructor_keyword="",
        constant_prefix="static readonly ", interfaces_pattern=" implements {bases}",
        source_language='ts',
    )


    def __init__(
        self,
        extension: str = 'ts',
        language_fn=tstypescript.language_typescript,
    ) -> None:
        super().__init__(
            extension,
            language_fn,
            {'class_declaration', 'abstract_class_declaration', 'interface_declaration'},
            {'function_declaration', 'method_definition', 'abstract_method_signature', 'method_signature'},
            extensions=(extension,),
            discovery_extensions=('ts', 'tsx'),
        )

    def get_container_kind(self, node: Node, source: bytes) -> str:
        return 'interface' if node.type == 'interface_declaration' else 'class'

    def get_superclasses(self, class_node: Node, source: bytes) -> list[str]:
        bases, interfaces = self.get_inheritance_types(class_node, source)
        return list(bases + interfaces)

    def get_inheritance_types(self, node: Node, source: bytes) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Separate class extension, interface implementation, and interface extension clauses."""
        bases: list[str] = []
        interfaces: list[str] = []
        heritage = self.find_child_by_type(node, 'class_heritage')
        for clause in heritage.named_children if heritage is not None else node.named_children:
            if clause.type == 'extends_clause':
                bases.append(self.get_text(clause, source)[len('extends'):].strip())
            elif clause.type == 'implements_clause':
                interfaces.extend(self.get_text(child, source) for child in clause.named_children)
            elif clause.type == 'extends_type_clause':
                bases.extend(self.get_text(child, source) for child in clause.named_children)
        return tuple(bases), tuple(interfaces)


    def _build_return_type(self, func_node: Node, source: bytes) -> str:
        # return_type field → type_annotation node, already includes ':'
        rt = func_node.child_by_field_name('return_type')
        return self.get_text(rt, source) if rt else ''

    def get_method_modifiers(self, func_node: Node, source: bytes) -> list[str]:
        """Extend shared ECMAScript modifiers with abstract method semantics."""
        mods = super().get_method_modifiers(func_node, source)
        if func_node.type == 'abstract_method_signature':
            mods.insert(0, 'abstract')
        return mods


    def get_visibility(self, func_node: Node, source: bytes) -> str:
        """Read access modifiers for rendered declarations as well as filtering."""
        if self.has_child_type(func_node, 'private_property_identifier'):
            return 'private'
        accessibility = self.find_child_by_type(func_node, 'accessibility_modifier')
        return self.get_text(accessibility, source) if accessibility is not None else 'public'

    @property
    def const_node_types(self) -> set[str]:
        return {'public_field_definition'}

    def format_const(self, node: Node, source: bytes) -> str | None:
        if not (self.has_child_type(node, 'static') and self.has_child_type(node, 'readonly')):
            return None
        name_node = node.child_by_field_name('name')
        if name_node is None:
            return None
        type_node = node.child_by_field_name('type')
        type_text = self.get_text(type_node, source) if type_node else ''
        name = self.get_text(name_node, source)
        return f'{name}{type_text}'

    def property_parameters(self, node: Node, source: bytes) -> list[Node]:
        """Select constructor parameters whose modifiers declare instance fields."""
        name = self.field(node, "name")
        container = self.field(node, "parameters")
        if name is None or self.get_text(name, source) != "constructor" or container is None:
            return []
        return [n for n in container.named_children
                if any(self.get_text(c, source) in {"public", "private", "protected", "readonly"}
                       for c in n.children)]
