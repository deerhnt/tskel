"""Value records shared by relation configuration, analysis, and rendering."""

from dataclasses import dataclass

CLASS_RELATION_KINDS = frozenset({"create_instance", "call_instance", "call_static", "references"})


@dataclass(frozen=True)
class RelationConfigure:
    """Select relation views without changing source discovery or binding analysis."""

    enable: bool = False
    include_import: bool = True
    class_kinds: frozenset[str] = frozenset({"create_instance", "references"})


@dataclass(frozen=True)
class RelationFact:
    """Retain syntax evidence independently of parser nodes and output settings."""

    kind: str
    target: str
    line: int
    start_byte: int
    scope: str = "<module>"
    binding: str = ""
    module: str = ""
    target_is_type: bool = False
    expression: str = ""
    source_expression: str = ""


@dataclass(frozen=True)
class DisplayRelation:
    """Describe one selected relation view after target association."""

    kind: str
    source: str
    target: str
    line: int
    source_file: str
    via: str = ""
    incoming: bool = False
    start_byte: int = 0
    expression: str = ""
    target_start_byte: int = -1
    target_file: str = ""
    source_expression: str = ""
    target_name: str = ""
    module: str = ""
