"""Common declaration rendering independent of concrete language handlers."""

from dataclasses import dataclass

from ..models import MemberDeclaration, ParameterDeclaration


@dataclass(frozen=True)
class LanguageStyle:
    """Render declaration values using configured layout and syntax hooks."""

    name: str
    function_keyword: str = ""
    parameter_pattern: str = "{name}: {type}"
    return_pattern: str = ": {type}"
    return_first: bool = False
    declaration_suffix: str = ""
    bases_pattern: str = " : {bases}"
    comment_prefix: str = "//"
    visibility: bool = False
    member_indent: int = 2
    constant_prefix: str = "const "
    constructor_keyword: str | None = None
    container_names: tuple[tuple[str, str], ...] = ()
    interfaces_pattern: str = ""
    public_keyword: str = ""
    source_language: str = ""
    bases_separator: str = ", "

    def signature(self, member: MemberDeclaration, diagram: bool = False) -> str:
        """Render a header; diagram notation supplies its own declaration modifiers."""
        text = f"{member.name}({self._parameters(member)})"
        if not diagram:
            text += self._signature_effects(member)
        if member.type_name:
            annotation = self.return_pattern.format(type=member.type_name)
            text = annotation + text if self.return_first else text + annotation
        if diagram:
            return text
        return self._modifiers(member) + self._function_prefix(member) + text + self.declaration_suffix

    def attribute(self, member: MemberDeclaration) -> str:
        return self._typed_name(member.name, member.type_name)

    def constant(self, member: MemberDeclaration) -> str:
        return self.constant_prefix + self.attribute(member)

    def container(self, kind: str, name: str, bases: tuple[str, ...], interfaces: tuple[str, ...] = ()) -> str:
        kind = dict(self.container_names).get(kind, kind)
        if not self.interfaces_pattern:
            bases += interfaces
        parents = self.bases_pattern.format(bases=self.bases_separator.join(bases)) if bases else ""
        if interfaces and self.interfaces_pattern:
            parents += self.interfaces_pattern.format(bases=", ".join(interfaces))
        return f"{kind} {name}{parents}{self.declaration_suffix}"

    def documentation(self, lines: list[str], indent: int) -> list[str]:
        return ["  " * indent + self.comment_prefix + " " + line for line in lines]

    def decorators(self, member: MemberDeclaration) -> list[str]:
        return []

    def _signature_effects(self, member: MemberDeclaration) -> str:
        return ""

    def _function_prefix(self, member: MemberDeclaration) -> str:
        prefix = self.function_keyword
        if member.language == self.source_language and member.declaration_keyword:
            prefix = member.declaration_keyword + " "
        if member.is_constructor and self.constructor_keyword is not None:
            prefix = self.constructor_keyword
        return prefix

    def _parameters(self, member: MemberDeclaration) -> str:
        if not member.parameter_declarations:
            return ", ".join(part.strip().replace("\r", "").replace("\n", " ") for part in member.parameters)
        same_style = member.language == self.source_language
        return ", ".join(self._parameter(parameter, same_style) for parameter in member.parameter_declarations)

    def _parameter(self, parameter: ParameterDeclaration, same_style: bool) -> str:
        """Preserve complex bindings while translating independently parsed parts."""
        if same_style or parameter.is_receiver or not parameter.name or not parameter.name.lstrip("$").isidentifier():
            return parameter.source.strip().replace("\r", "").replace("\n", " ")
        text = self._typed_name(self._parameter_name(parameter.name), parameter.type_name)
        return text + (" = " + parameter.default_value if parameter.default_value else "")

    def _parameter_name(self, name: str) -> str:
        return name.lstrip("$")

    def _typed_name(self, name: str, type_name: str) -> str:
        return self.parameter_pattern.format(name=name, type=type_name) if type_name else name

    def _modifier_names(self, member: MemberDeclaration) -> list[str]:
        return [item for item in member.modifiers
                if item in {"static", "abstract", "async", "suspend", "override", "final", "virtual", "unsafe",
                            "inline", "open", "get", "set"}]

    def _modifiers(self, member: MemberDeclaration) -> str:
        modifiers = self._modifier_names(member)
        if self.public_keyword and member.visibility == "public":
            modifiers.insert(0, self.public_keyword)
        if self.visibility and member.is_method and member.visibility != "package":
            modifiers.insert(0, member.visibility)
        return " ".join(modifiers) + " " if modifiers else ""
