"""Source declarations retained independently of document syntax."""

from dataclasses import dataclass

from .relation.relation_models import RelationFact


@dataclass(frozen=True)
class ParameterDeclaration:
    """Retain source syntax alongside independently addressable parameter parts."""

    name: str
    type_name: str = ""
    default_value: str = ""
    source: str = ""
    is_receiver: bool = False


@dataclass(frozen=True)
class MemberDeclaration:
    """Describe a method or attribute without diagram markup."""

    name: str
    parameters: tuple[str, ...] = ()
    type_name: str = ""
    visibility: str = "public"
    modifiers: tuple[str, ...] = ()
    is_attribute: bool = False
    documentation: tuple[str, ...] = ()
    parameter_declarations: tuple[ParameterDeclaration, ...] = ()
    language: str = ""
    is_method: bool = False
    is_constructor: bool = False
    declaration_keyword: str = ""
    start_byte: int | None = None
    end_byte: int | None = None
    is_constant: bool = False
    source_parameters: tuple[ParameterDeclaration, ...] = ()
    source: str = ""
    global_documentation: tuple[str, ...] = ()
    line: int | None = None


@dataclass(frozen=True)
class ClassDeclaration:
    """Identify a source container and its directly owned members."""

    name: str
    qualified_name: str
    kind: str
    start_byte: int
    end_byte: int
    bases: tuple[str, ...] = ()
    members: tuple[MemberDeclaration, ...] = ()
    documentation: tuple[str, ...] = ()
    is_abstract: bool = False
    modifiers: tuple[str, ...] = ()
    visibility: str = ""
    source: str = ""
    interfaces: tuple[str, ...] = ()
    line: int | None = None


@dataclass(frozen=True)
class FileStructure:
    """Keep detached declarations and binding evidence from one parsed file."""

    classes: tuple[ClassDeclaration, ...] = ()
    symbols: tuple[RelationFact, ...] = ()
    documentation: tuple[str, ...] = ()
    class_names: tuple[str, ...] = ()
    functions: tuple[MemberDeclaration, ...] = ()
    language: str = ""
    attributes: tuple[MemberDeclaration, ...] = ()
    file_documentation: tuple[str, ...] | None = None
    source_containers: tuple[ClassDeclaration, ...] = ()
