"""Records and defaults for effective settings and explicit CLI overrides."""

from dataclasses import dataclass, field

from ..extraction.comment_extractor import CommentType
from ..extraction.find_rules import FindRule
from ..relation.relation_models import RelationConfigure


OUTPUT_EXTENSIONS = {"text": ".txt", "plantuml": ".puml", "mermaid": ".mmd", "json": ".json"}
JSON_LEVELS = range(1, 6)
DEFAULT_JSON_LEVEL = JSON_LEVELS[-1]


def default_output_file(output_format: str) -> str:
    return ".tskel" + OUTPUT_EXTENSIONS[output_format]


DEFAULT_OUTPUT_FILE = default_output_file("text")
DEFAULT_CONFIG_FILE = "tskel.yaml"
DEFAULT_SEGMENT_DIR = ".tskel"


@dataclass
class CliOverrides:
    config: str | None = None
    paths: list[str] | None = None
    file: str | None = None
    segment: int | None = None
    enable_comment: bool | None = None
    comment_scope: list[str] | None = None
    excludes: list[str] | None = None
    filters: list[str] | None = None
    disable_gitignore: bool | None = None
    lang: str | None = None
    public_only: bool | None = None
    format: str | None = None
    style: str | None = None
    quiet: bool | None = None
    color: bool | None = None
    globs: list[str] | None = None
    json_compact: bool = False
    json_level: int | None = None


@dataclass
class GeneratorConfig:
    paths: list[str] = field(default_factory=lambda: ["./"])
    file: str | None = None
    segment: int = 0
    segment_dir: str = DEFAULT_SEGMENT_DIR
    enable_comment: bool = True
    comment_scope: set[CommentType] = field(default_factory=lambda: {CommentType.ALL})
    excludes: list[str] = field(default_factory=list)
    filters: list[str] = field(default_factory=list)
    disable_gitignore: bool = False
    disable_excludes_default: bool = False
    public_only: bool = False
    lang: str | None = None
    comment_tag_lines: bool = True
    comment_tag_disable_lines: bool = False
    find_rules: list[FindRule] = field(default_factory=list)
    relation: RelationConfigure = field(default_factory=RelationConfigure)
    format: str = "text"
    style: str = "auto"
    quiet: bool = False
    color: bool = False
    globs: list[str] = field(default_factory=list)
    file_auto_enabled: bool = field(default=False, init=False)
    json_compact: bool = False
    json_level: int = DEFAULT_JSON_LEVEL
    title: str | None = None
