"""Format-independent class diagram data."""

from dataclasses import dataclass, field

from ..models import ClassDeclaration


@dataclass(frozen=True)
class DiagramNode:
    """Give a source declaration a unique document identifier."""

    identifier: str
    path: str
    declaration: ClassDeclaration


@dataclass(frozen=True, order=True)
class DiagramEdge:
    source: str
    target: str
    kind: str


@dataclass(frozen=True)
class DiagramGraph:
    nodes: tuple[DiagramNode, ...] = ()
    edges: tuple[DiagramEdge, ...] = ()
    documentation: dict[str, tuple[str, ...]] = field(default_factory=dict)
