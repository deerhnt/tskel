"""Generated documents and their detached metadata."""

from dataclasses import dataclass, field


@dataclass
class PartitionDocument:
    relative_path: str
    document: str
    class_names: list[str]


@dataclass
class GenerationResult:
    document: str
    report: str
    processed_file_count: int
    class_names: list[str]
    total_size_bytes: int
    partitions: list[PartitionDocument] = field(default_factory=list)
    line_kinds: dict[int, str] = field(default_factory=dict)
