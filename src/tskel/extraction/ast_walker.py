from dataclasses import dataclass, field, replace

from tree_sitter import Node

from .comment_extractor import CommentExtractor, CommentType, resolve_comment_types
from ..language_handlers import LanguageHandler, select_style


@dataclass
class AstWalkResult:
    lines: list[str]
    class_names: list[str]
    # Each span stores source start/end bytes, rendered header index, and indentation.
    spans: list[tuple[int, int, int, int]] = field(default_factory=list)
    line_kinds: dict[int, str] = field(default_factory=dict)


class AstWalker:
    """Traverses a tree-sitter AST and produces structure and class metadata."""

    def __init__(
        self,
        handler: LanguageHandler,
        include_comments: bool = False,
        comment_extractor: CommentExtractor | None = None,
        comment_types: set[CommentType] | None = None,
        public_only: bool = False,
        retain_constructors: bool = False,
        style: str = "auto",
    ) -> None:
        self._handler = handler
        self._comment_types = resolve_comment_types(include_comments, comment_types)
        self._comment_extractor = (
            comment_extractor if comment_extractor is not None else CommentExtractor(handler.comment_node_types)
        )
        self._public_only = public_only
        self._retain_constructors = retain_constructors
        self._style = select_style(style, handler.extension) if style != "simple" else None

    def walk(self, node: Node, source: bytes, indent: int = 0) -> list[str]:
        """Traverse the AST and return only the rendered structure lines."""
        return self.walk_with_metadata(node, source, indent).lines

    def walk_with_metadata(
        self, node: Node, source: bytes, indent: int = 0, class_path: tuple[str, ...] = ()
    ) -> AstWalkResult:
        result = self._walk_node(node, source, indent, class_path)
        if node.parent is None:
            self._preserve_exports(node, source, result)
        return result

    def _walk_node(
        self, node: Node, source: bytes, indent: int, class_path: tuple[str, ...],
    ) -> AstWalkResult:
        """Render one declaration or recursively visit its children."""
        node_type = node.type

        if node.parent is None and node_type == "module" and indent == 0:
            result = self._walk_children(node, source, indent, class_path)
            documentation = (
                self._documentation(node, source, indent) if self._should_include_comments(node, indent) else []
            )
            return AstWalkResult(documentation + result.lines, result.class_names,
                                 [(start, end, index + len(documentation), depth) for start, end, index, depth in result.spans],
                                 {**dict.fromkeys(range(len(documentation)), "comment"),
                                  **{index + len(documentation): kind for index, kind in result.line_kinds.items()}})

        if self._handler.decorated_definition_type and node_type == self._handler.decorated_definition_type:
            return self._handle_decorated(node, source, indent, class_path)

        if self._handler.is_class_node(node):
            return self._handle_class(node, source, indent, class_path)

        if self._handler.is_function_node(node):
            return self._handle_function(node, source, indent, class_path)

        if node_type in self._handler.const_node_types and (class_path or self._handler.is_external_method(node)):
            return self._handle_const(node, source, indent, class_path)

        return self._walk_children(node, source, indent, class_path)

    def _preserve_exports(self, root: Node, source: bytes, result: AstWalkResult) -> None:
        """Preserve explicit exports in structure output without relation analysis."""
        before: list[str] = []
        headers = {start: index for start, _end, index, _depth in result.spans}
        declarations: dict[str, int] = {}
        targets: list[str] = []
        pending = [root]
        while pending:
            node = pending.pop()
            targets.extend(target for target, _binding, _module in self._handler.get_export_bindings(node, source))
            if self._handler.is_class_node(node) or self._handler.is_function_node(node):
                name = self._handler.extract_name(node, source)
                if name and node.start_byte in headers:
                    declarations.setdefault(name, headers[node.start_byte])
            else:
                pending.extend(reversed(node.named_children))
        for target in targets:
            self._mark_export(target, result.lines, before, declarations.get(target.split(" as ", 1)[0]))
        if before:
            prefix = before + ([""] if result.lines else [])
            result.lines = prefix + result.lines
            result.spans = [(start, end, index + len(prefix), depth)
                            for start, end, index, depth in result.spans]
            result.line_kinds = {index + len(prefix): kind for index, kind in result.line_kinds.items()}

    def _mark_export(self, target: str, structure: list[str], before: list[str], index: int | None) -> None:
        """Mark a rendered declaration or retain a concise standalone export."""
        if index is not None:
            if not structure[index].startswith("export "):
                structure[index] = "export " + structure[index]
            return
        statement = target if target.startswith(("export ", "exports ", "pub use ")) else f"export {target}"
        if statement not in before:
            before.append(statement)

    def _walk_children(self, node: Node, source: bytes, indent: int, class_path: tuple[str, ...]) -> AstWalkResult:
        lines: list[str] = []
        class_names: list[str] = []
        spans: list[tuple[int, int, int, int]] = []
        line_kinds: dict[int, str] = {}
        for child in node.children:
            result = self._walk_child(child, source, indent, class_path)
            if lines and result.lines and lines[-1] != "":
                lines.append("")
            spans.extend((start, end, index + len(lines), depth) for start, end, index, depth in result.spans)
            line_kinds.update({index + len(lines): kind for index, kind in result.line_kinds.items()})
            lines.extend(result.lines)
            class_names.extend(result.class_names)
        return AstWalkResult(lines, class_names, spans, line_kinds)

    def _walk_child(self, child: Node, source: bytes, indent: int, class_path: tuple[str, ...]) -> AstWalkResult:
        result = self.walk_with_metadata(child, source, indent, class_path)
        if child.type == "block":
            comments = self._comments(child, source, indent)
            result.spans = [(start, end, index + len(comments), depth) for start, end, index, depth in result.spans]
            result.line_kinds = {
                **dict.fromkeys(range(len(comments)), "comment"),
                **{index + len(comments): kind for index, kind in result.line_kinds.items()},
            }
            result.lines = comments + result.lines
        return result

    def _handle_class(
        self, node: Node, source: bytes, indent: int, class_path: tuple[str, ...], comment_node: Node | None = None
    ) -> AstWalkResult:
        name = self._handler.extract_name(node, source)
        if not name:
            return AstWalkResult([], [])

        kind = self._handler.get_container_kind(node, source)
        parents = self._handler.get_superclasses(node, source)
        header = f'{kind} {name}({", ".join(parents)}):' if parents else f"{kind} {name}:"
        if self._style is not None:
            bases, interfaces = self._handler.get_inheritance_types(node, source)
            header = self._style.container(self._handler.get_native_container_kind(node, source), name, bases, interfaces)
        qualified_name = ".".join((*class_path, name))
        lines = self._comments(node, source, indent, comment_node)
        line_kinds = dict.fromkeys(range(len(lines)), "comment")
        lines.append(f"{'  ' * indent}{header}")
        class_names = [qualified_name] if kind == "class" else []
        spans = [(node.start_byte, node.end_byte, len(lines) - 1, indent)]
        line_kinds[len(lines) - 1] = "container"

        for child in node.children:
            result = self._walk_child(child, source, indent + 1, (*class_path, name))
            spans.extend((start, end, index + len(lines), depth) for start, end, index, depth in result.spans)
            line_kinds.update({index + len(lines): kind for index, kind in result.line_kinds.items()})
            lines.extend(result.lines)
            class_names.extend(result.class_names)

        if indent == 0:
            lines.extend(["", ""])
        return AstWalkResult(lines, class_names, spans, line_kinds)

    def _handle_function(
        self,
        node: Node,
        source: bytes,
        indent: int,
        class_path: tuple[str, ...],
        extra_modifiers: list[str] | None = None,
        comment_node: Node | None = None,
    ) -> AstWalkResult:
        is_member = bool(class_path) or self._handler.is_external_method(node)
        if self._public_only and is_member and not self._handler.is_public_method(node, source):
            return AstWalkResult([], [])
        if not self._retain_constructors and self._handler.is_trivial_constructor(node, source):
            return AstWalkResult([], [])
        if self._style is not None:
            return self._handle_styled_function(node, source, indent, is_member, comment_node)
        sig = self._handler.build_func_signature(node, source)
        if not sig:
            return AstWalkResult([], [])

        modifiers = self._get_function_modifiers(node, source, indent, extra_modifiers or [])

        mod_str = f"[{', '.join(modifiers)}] " if modifiers else ""
        lines = self._comments(node, source, indent, comment_node)
        line_kinds = dict.fromkeys(range(len(lines)), "comment")
        padding = " " * (indent * 2 + (self._handler.SIMPLE_MEMBER_OFFSET if indent else 0))
        lines.append(f"{padding}{mod_str}{sig}")
        line_kinds[len(lines) - 1] = "attribute" if "property" in modifiers else "callable"
        return AstWalkResult(lines, [], [(node.start_byte, node.end_byte, len(lines) - 1, indent)],
                     line_kinds)

    def _handle_styled_function(
        self, node: Node, source: bytes, indent: int, is_member: bool, comment_node: Node | None,
    ) -> AstWalkResult:
        """Render parsed signature metadata while retaining source spans for relations."""
        member = self._handler.parse_function(node, source)
        if member is None:
            return AstWalkResult([], [])
        if member.is_method != is_member:
            member = replace(member, is_method=is_member)
        assert self._style is not None
        padding = " " * (max(0, indent * 2 - 2 + self._style.member_indent) if indent else 0)
        lines = self._comments(node, source, indent, comment_node)
        line_kinds = dict.fromkeys(range(len(lines)), "comment")
        lines.extend(padding + decorator for decorator in self._style.decorators(member))
        lines.append(padding + self._style.signature(member))
        line_kinds[len(lines) - 1] = "attribute" if member.is_attribute else "callable"
        return AstWalkResult(lines, [], [(node.start_byte, node.end_byte, len(lines) - 1, indent)],
                     line_kinds)

    def _get_function_modifiers(self, node: Node, source: bytes, indent: int, extra_modifiers: list[str]) -> list[str]:
        """Combine visibility, decorator, and language-specific method modifiers."""
        modifiers = []
        if indent > 0:
            visibility = self._handler.get_visibility_modifier(node, source, extra_modifiers)
            if visibility is not None:
                modifiers.append(visibility)
        modifiers.extend(extra_modifiers)
        modifiers.extend(self._handler.get_method_modifiers(node, source))
        return modifiers

    def _handle_decorated(self, node: Node, source: bytes, indent: int, class_path: tuple[str, ...]) -> AstWalkResult:
        decorators = self._handler.get_decorators(node, source)
        for child in node.children:
            if self._handler.is_function_node(child):
                return self._handle_function(
                    child, source, indent, class_path, extra_modifiers=decorators, comment_node=node
                )
            if self._handler.is_class_node(child):
                return self._handle_class(child, source, indent, class_path, comment_node=node)
        return AstWalkResult([], [])

    def _handle_const(self, node: Node, source: bytes, indent: int, class_path: tuple[str, ...]) -> AstWalkResult:
        text = self._handler.format_const(node, source)
        if not text:
            return AstWalkResult([], [])
        lines = self._comments(node, source, indent)
        line_kinds = dict.fromkeys(range(len(lines)), "comment")
        declaration_start = len(lines)
        if self._style is not None:
            lines.extend("  " * indent + self._style.constant(member)
                         for member in self._handler.parse_attributes(node, source))
        else:
            lines.extend(f"{'  ' * indent}const {constant}"
                         for constant in self._handler.format_constants(node, source))
        line_kinds.update(dict.fromkeys(range(declaration_start, len(lines)), "attribute"))
        return AstWalkResult(lines, [], line_kinds=line_kinds)

    def _comments(self, node: Node, source: bytes, indent: int, comment_node: Node | None = None) -> list[str]:
        if not self._should_include_comments(node, indent):
            return []
        anchor = comment_node or self._handler.get_comment_anchor_node(node)
        if self._style is not None:
            comments = self._comment_extractor.extract_lines(anchor, source)
            if not comments:
                docstring = self._handler.get_docstring_content_node(node)
                if docstring is not None:
                    comments = self._comment_extractor.normalize_text(self._handler.get_text(docstring, source))
            return self._style.documentation(comments, indent)
        comments = self._comment_extractor.extract(anchor, source, indent)
        if comments:
            return comments
        return self._documentation(node, source, indent)

    def _documentation(self, node: Node, source: bytes, indent: int) -> list[str]:
        docstring_node = self._handler.get_docstring_content_node(node)
        return self._format_documentation(docstring_node, source, indent)

    def _format_documentation(self, docstring_node: Node | None, source: bytes, indent: int) -> list[str]:
        if docstring_node is None:
            return []
        documentation = self._handler.get_text(docstring_node, source)
        if self._style is not None:
            return self._style.documentation(self._comment_extractor.normalize_text(documentation), indent)
        return self._comment_extractor.format_text(documentation, indent)

    def _should_include_comments(self, node: Node, indent: int) -> bool:
        comment_type = self._get_comment_type(node, indent)
        return comment_type is not None and (
            CommentType.ALL in self._comment_types or comment_type in self._comment_types
        )

    def _get_comment_type(self, node: Node, indent: int) -> CommentType | None:
        if node.parent is None and node.type == "module":
            return CommentType.GLOBAL
        if self._handler.is_class_node(node):
            return CommentType.CLASS
        if self._handler.is_function_node(node):
            return CommentType.METHOD if indent > 0 else CommentType.GLOBAL
        if node.type == "block" and indent > 0:
            return CommentType.METHOD
        if node.type in self._handler.const_node_types:
            return CommentType.GLOBAL
        return None
