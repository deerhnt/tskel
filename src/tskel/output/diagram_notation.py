"""Shared diagram assembly with syntax-specific renderers."""

from abc import ABC, abstractmethod
import hashlib

from .diagram_models import DiagramEdge, DiagramGraph, DiagramNode
from ..models import MemberDeclaration
from ..language_handlers import select_style


class DiagramNotation(ABC):
    """Assemble a whole diagram while delegating notation and escaping."""

    _VISIBILITY = {"public": "+", "protected": "#", "private": "-", "package": "~", "internal": "~"}

    def __init__(self, style: str = "auto") -> None:
        self._style = style

    def render(self, graph: DiagramGraph, links: tuple[str, ...] = (), overview: bool = False) -> str:
        lines = self._header()
        for link in links:
            lines.append(self._comment(link))
        for path, docs in sorted(graph.documentation.items()):
            lines.extend(self._comment(f"{path}: {line}") for line in docs)
        paths = sorted({node.path for node in graph.nodes})
        for path_index, path in enumerate(paths):
            if path_index:
                lines.append("")
            identifier = "p_" + hashlib.sha256(path.encode("utf-8")).hexdigest()[:16]
            lines.append(self._package_start(path, identifier))
            first_class = True
            for node in graph.nodes:
                if node.path == path:
                    if not first_class:
                        lines.append("")
                    lines.extend("  " + line for line in self._class(node, overview))
                    first_class = False
            lines.append("}")
        lines.extend(self._edge(edge) for edge in graph.edges)
        if not graph.nodes:
            lines.extend(self._empty())
        lines.extend(self._footer())
        return "\n".join(lines)

    def _parameters(self, member: MemberDeclaration) -> str:
        return ", ".join(" ".join(parameter.split()) for parameter in member.parameters)

    @abstractmethod
    def _header(self) -> list[str]: ...

    @abstractmethod
    def _footer(self) -> list[str]: ...

    @abstractmethod
    def _comment(self, text: str) -> str: ...

    @abstractmethod
    def _package_start(self, path: str, identifier: str) -> str: ...

    @abstractmethod
    def _class(self, node: DiagramNode, overview: bool) -> list[str]: ...

    def _edge(self, edge: DiagramEdge) -> str:
        if edge.kind == "inheritance":
            return f"{edge.target} <|-- {edge.source}"
        return f"{edge.source} ..> {edge.target} : {edge.kind}"

    @abstractmethod
    def _empty(self) -> list[str]: ...


class PlantUmlNotation(DiagramNotation):
    """Render class graphs using PlantUML notation and escaped notes."""

    def _header(self) -> list[str]:
        return ["@startuml", "skinparam classAttributeIconSize 0", "hide empty members"]

    def _footer(self) -> list[str]:
        return ["@enduml"]

    def _comment(self, text: str) -> str:
        return "' " + " ".join(text.splitlines())

    def _quote(self, text: str) -> str:
        return text.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "\\n")

    def _package_start(self, path: str, identifier: str) -> str:
        return f'package "{self._quote(path)}" as {identifier} {{'

    def _class(self, node: DiagramNode, overview: bool) -> list[str]:
        declaration = node.declaration
        kind = declaration.kind if declaration.kind in {"interface", "enum"} else "class"
        if kind == "class" and declaration.is_abstract:
            kind = "abstract class"
        stereotype = " <<struct>>" if declaration.kind == "struct" else ""
        lines = [f'{kind} "{self._quote(declaration.name)}" as {node.identifier}{stereotype} {{']
        members = () if overview else declaration.members
        lines.extend("  " + self._member(member) for member in members)
        lines.append("}")
        if declaration.documentation and not overview:
            lines.append(f"note top of {node.identifier} : {self._quote(chr(10).join(declaration.documentation))}")
        for member in members:
            if member.documentation and member.name.isidentifier() and sum(item.name == member.name for item in members) == 1:
                text = self._quote("\n".join(member.documentation)).replace("end note", "end&#32;note").replace("@", "&#64;")
                lines.extend([f"note right of {node.identifier}::{member.name}", text, "end note"])
        return lines

    def _member(self, member: MemberDeclaration) -> str:
        flags = ""
        if member.is_attribute and "(" in member.type_name:
            flags += "{field} "
        if "abstract" in member.modifiers:
            flags += "{abstract} "
        if set(member.modifiers) & {"static", "classmethod"}:
            flags += "{static} "
        if self._style != "simple":
            style = select_style(self._style, member.language)
            signature = style.attribute(member) if member.is_attribute else style.signature(member, diagram=True)
            return self._VISIBILITY.get(member.visibility, "+") + " " + flags + self._quote(signature)
        name = self._quote(member.name)
        signature = name if member.is_attribute else f"{name}({self._parameters(member)})"
        type_name = " ".join(member.type_name.split())
        result = f" : {type_name}" if type_name else ""
        return self._VISIBILITY.get(member.visibility, "+") + " " + flags + signature.replace("\n", " ") + result

    def _empty(self) -> list[str]:
        return ['note "No classes found" as empty_diagram']


class MermaidNotation(DiagramNotation):
    """Render class graphs using Mermaid class-diagram syntax."""

    def _header(self) -> list[str]:
        return ["classDiagram"]

    def _footer(self) -> list[str]:
        return []

    def _comment(self, text: str) -> str:
        return "%% " + " ".join(text.splitlines())

    def _quote(self, text: str) -> str:
        return text.replace("&", "&amp;").replace('"', "&quot;").replace("\r", "").replace("\n", "\\n")

    def _package_start(self, path: str, identifier: str) -> str:
        return f'namespace {identifier}["{self._quote(path)}"] {{'

    def _class(self, node: DiagramNode, overview: bool) -> list[str]:
        declaration = node.declaration
        lines = [f'class {node.identifier}["{self._quote(declaration.name)}"] {{']
        stereotype = {"interface": "Interface", "enum": "Enumeration", "struct": "struct"}.get(declaration.kind)
        if declaration.is_abstract:
            stereotype = stereotype or "Abstract"
        if stereotype:
            lines.append(f"  <<{stereotype}>>")
        if not overview:
            lines.extend("  " + self._member(member) for member in declaration.members)
        lines.append("}")
        if declaration.documentation and not overview:
            lines.append(f'note for {node.identifier} "{self._quote(chr(10).join(declaration.documentation))}"')
        return lines

    def _member(self, member: MemberDeclaration) -> str:
        visibility = self._VISIBILITY.get(member.visibility, "+")
        type_name = self._member_text(member.type_name)
        if self._style != "simple":
            style = select_style(self._style, member.language)
            text = self._member_text(style.attribute(member) if member.is_attribute else style.signature(member, diagram=True),
                                     preserve_whitespace=True)
            if member.is_attribute:
                text = text.replace("(", "&#40;").replace(")", "&#41;")
        elif member.is_attribute:
            type_name = type_name.replace("(", "&#40;").replace(")", "&#41;")
            text = f"{type_name} {member.name}".strip()
        else:
            text = f"{member.name}({self._member_text(self._parameters(member))})"
            if type_name:
                text += " " + type_name
        if set(member.modifiers) & {"static", "classmethod"}:
            text += "$"
        elif "abstract" in member.modifiers:
            text += "*"
        return visibility + text

    def _member_text(self, text: str, preserve_whitespace: bool = False) -> str:
        """Encode generic delimiters and unsupported generic commas without changing parameter commas."""
        result: list[str] = []
        depth = 0
        normalized = text.replace("\r", "").replace("\n", " ") if preserve_whitespace else " ".join(text.split())
        for character in normalized:
            if character in "[<":
                depth += 1
                result.append("~")
            elif character == ">" and depth == 0:
                result.append("&gt;")
            elif character in "]>":
                depth = max(0, depth - 1)
                result.append("~")
            elif character == "," and depth:
                result.append("/")
            else:
                result.append({"{": "&#123;", "}": "&#125;", '"': "&quot;"}.get(character, character))
        return "".join(result)

    def _empty(self) -> list[str]:
        return ['note "No classes found"']
