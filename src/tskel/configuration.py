from dataclasses import dataclass, field
from pathlib import Path
import re

import yaml

from .extraction.comment_extractor import CommentType
from .extraction.find_rules import FindRule, FindTarget
from .relation.relation_models import RelationConfigure, CLASS_RELATION_KINDS
from .language_handlers import STYLE_NAMES

OUTPUT_EXTENSIONS = {"text": ".txt", "plantuml": ".puml", "mermaid": ".mmd", "json": ".json"}
JSON_LEVELS = range(1, 6)
DEFAULT_JSON_LEVEL = JSON_LEVELS[-1]


def default_output_file(output_format: str) -> str:
    return ".tskel" + OUTPUT_EXTENSIONS[output_format]


DEFAULT_OUTPUT_FILE = default_output_file("text")
DEFAULT_CONFIG_FILE = "tskel.yaml"
DEFAULT_SEGMENT_DIR = ".tskel"
_SUPPORTED_KEYS = {
    "paths", "file", "quiet", "segment", "segment_dir", "comment", "comment_tag", "excludes", "filters", "globs",
    "disable_gitignore", "disable_excludes_default", "public_only", "lang", "find_rules", "relation", "format", "style", "json_level", "title",
}


class ConfigurationError(ValueError):
    """Raised when YAML or CLI configuration cannot be validated."""


def validate_json_level(value: object) -> int:
    """Reject non-integers and levels outside the supported range."""
    if type(value) is not int or value not in JSON_LEVELS:
        raise ConfigurationError("json_level must be an integer from 1 to 5.")
    return value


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


class ConfigurationLoader:
    """Loads safe YAML configuration and merges explicit CLI overrides."""

    def load(self, overrides: CliOverrides, cwd: str | None = None) -> GeneratorConfig:
        working_directory = Path(cwd or Path.cwd())
        values = self._load_yaml(overrides.config, working_directory)
        config = GeneratorConfig()

        self._load_output_settings(config, values)
        if "comment" in values:
            self._load_comment_settings(config, values["comment"])
        if "comment_tag" in values:
            self._load_comment_tag_settings(config, values["comment_tag"])
        self._load_filter_settings(config, values)
        self._load_extraction_settings(config, values)
        self._apply_cli_overrides(config, overrides)
        if config.file == "":
            config.file = default_output_file(config.format)
        return config

    def _load_output_settings(self, config: GeneratorConfig, values: dict[str, object]) -> None:
        """Apply YAML source paths and output destinations."""
        if "title" in values:
            config.title = self._require_string("title", values["title"])
        if "quiet" in values:
            config.quiet = self._require_bool("quiet", values["quiet"])
        if "format" in values:
            config.format = self._require_format(values["format"])
        if "json_level" in values:
            config.json_level = validate_json_level(values["json_level"])
        if "style" in values:
            config.style = self._require_style(values["style"])
        if "paths" in values:
            config.paths = self._require_paths(values["paths"])
        if "file" in values:
            config.file = self._require_file(values["file"])
        if "segment" in values:
            config.segment = self._require_segment("segment", values["segment"])
        if "segment_dir" in values:
            config.segment_dir = self._require_string("segment_dir", values["segment_dir"])

    def _load_filter_settings(self, config: GeneratorConfig, values: dict[str, object]) -> None:
        """Apply YAML source filtering settings."""
        if "excludes" in values:
            config.excludes = self._require_string_list("excludes", values["excludes"])
        if "globs" in values:
            config.globs = self._require_string_list("globs", values["globs"])
        if "filters" in values:
            config.filters = self._require_string_list("filters", values["filters"])
        if "disable_gitignore" in values:
            config.disable_gitignore = self._require_bool("disable_gitignore", values["disable_gitignore"])
        if "disable_excludes_default" in values:
            config.disable_excludes_default = self._require_bool(
                "disable_excludes_default", values["disable_excludes_default"]
            )

    def _load_extraction_settings(self, config: GeneratorConfig, values: dict[str, object]) -> None:
        """Apply YAML declaration, search, and relation settings."""
        if "public_only" in values:
            config.public_only = self._require_bool("public_only", values["public_only"])
        if "lang" in values and values["lang"] is not None:
            config.lang = self._require_string("lang", values["lang"])
        if "find_rules" in values:
            config.find_rules = self._require_find_rules(values["find_rules"])
        if "relation" in values:
            config.relation = self._load_relation_settings(values["relation"])

    def _load_relation_settings(self, value: object) -> RelationConfigure:
        """Validate every relation option, including options under disabled sections."""
        settings = self._require_settings_mapping(
            "relation", value, {"enable", "include_import", "class"},
        )
        defaults = RelationConfigure()
        classes = self._require_settings_mapping("relation.class", settings.get("class", {}), set(CLASS_RELATION_KINDS))
        kinds = frozenset(
            kind for kind in CLASS_RELATION_KINDS
            if self._require_bool(f"relation.class.{kind}", classes.get(kind, kind in defaults.class_kinds))
        )
        return RelationConfigure(
            enable=self._require_bool("relation.enable", settings.get("enable", defaults.enable)),
            include_import=self._require_bool(
                "relation.include_import", settings.get("include_import", defaults.include_import),
            ),
            class_kinds=kinds,
        )

    def _load_comment_settings(self, config: GeneratorConfig, value: object) -> None:
        settings = self._require_settings_mapping("comment", value, {"enable", "scope"})
        if "enable" in settings:
            config.enable_comment = self._require_bool("comment.enable", settings["enable"])
        if "scope" in settings:
            config.comment_scope = self._require_comment_types("comment.scope", settings["scope"])

    def _load_comment_tag_settings(self, config: GeneratorConfig, value: object) -> None:
        settings = self._require_settings_mapping("comment_tag", value, {"enable", "disable_lines"})
        if "enable" in settings:
            config.comment_tag_lines = self._require_bool("comment_tag.enable", settings["enable"])
        if "disable_lines" in settings:
            config.comment_tag_disable_lines = self._require_bool(
                "comment_tag.disable_lines", settings["disable_lines"]
            )

    def _require_settings_mapping(self, name: str, value: object, allowed_keys: set[str]) -> dict[str, object]:
        if not isinstance(value, dict):
            raise ConfigurationError(f"Configuration key '{name}' must be a mapping.")
        unknown_keys = set(value) - allowed_keys
        if unknown_keys:
            names = ", ".join(sorted(str(key) for key in unknown_keys))
            raise ConfigurationError(f"Unsupported configuration key(s) in '{name}': {names}.")
        return value

    def _load_yaml(self, config_path: str | None, cwd: Path) -> dict[str, object]:
        path = Path(config_path) if config_path else cwd / DEFAULT_CONFIG_FILE
        if not path.is_file():
            if config_path:
                raise ConfigurationError(f"Configuration file '{path}' was not found.")
            return {}

        try:
            with path.open("r", encoding="utf-8") as file_handle:
                loaded = yaml.safe_load(file_handle)
        except yaml.YAMLError as error:
            raise ConfigurationError(f"Invalid YAML in '{path}': {error}") from error
        except OSError as error:
            raise ConfigurationError(f"Could not read configuration file '{path}': {error}") from error

        if loaded is None:
            return {}
        if not isinstance(loaded, dict):
            raise ConfigurationError(f"Configuration file '{path}' must contain a mapping.")

        unknown_keys = set(loaded) - _SUPPORTED_KEYS
        if unknown_keys:
            names = ", ".join(sorted(str(key) for key in unknown_keys))
            raise ConfigurationError(f"Unsupported configuration key(s): {names}.")
        return loaded

    def _apply_cli_overrides(self, config: GeneratorConfig, overrides: CliOverrides) -> None:
        if overrides.quiet is not None:
            config.quiet = overrides.quiet
        if overrides.color is not None:
            config.color = overrides.color
        if overrides.format is not None:
            config.format = self._require_format(overrides.format)
            config.json_compact = overrides.json_compact
        if overrides.json_level is not None:
            config.json_level = validate_json_level(overrides.json_level)
        if overrides.style is not None:
            config.style = self._require_style(overrides.style)
        if overrides.paths is not None:
            config.paths = self._require_paths(overrides.paths)
        if overrides.file is not None:
            config.file = "" if overrides.file in {"1", "true"} else overrides.file
        if overrides.segment is not None:
            config.segment = self._require_segment("segment", overrides.segment)
            if config.file is None:
                config.file = ""
                config.file_auto_enabled = True
        if overrides.enable_comment is not None:
            config.enable_comment = overrides.enable_comment
        if overrides.comment_scope is not None:
            config.comment_scope = self._require_comment_types(
                "comment_scope", overrides.comment_scope, split_commas=True
            )
        if overrides.excludes is not None:
            config.excludes.extend(overrides.excludes)
        if overrides.globs is not None:
            config.globs.extend(self._require_string_list("globs", overrides.globs))
        if overrides.filters is not None:
            config.filters.extend(overrides.filters)
        if overrides.disable_gitignore is not None:
            config.disable_gitignore = overrides.disable_gitignore
        if overrides.lang is not None:
            config.lang = overrides.lang
        if overrides.public_only is not None:
            config.public_only = overrides.public_only

    def _require_file(self, value: object) -> str | None:
        """Normalize YAML output selection; an empty internal path requests the format default."""
        if value is False:
            return None
        if value is True:
            return ""
        if not isinstance(value, str) or not value:
            raise ConfigurationError("Configuration key 'file' must be a boolean or a non-empty filename.")
        return value

    def _require_format(self, value: object) -> str:
        if not isinstance(value, str) or value not in OUTPUT_EXTENSIONS:
            raise ConfigurationError("Configuration key 'format' must be one of: " + ", ".join(OUTPUT_EXTENSIONS) + ".")
        return value

    def _require_style(self, value: object) -> str:
        if not isinstance(value, str) or value not in STYLE_NAMES:
            raise ConfigurationError("Configuration key 'style' must be one of: " + ", ".join(STYLE_NAMES) + ".")
        return value

    def _require_bool(self, name: str, value: object) -> bool:
        if type(value) is not bool:
            raise ConfigurationError(f"Configuration key '{name}' must be a boolean.")
        return value

    def _require_segment(self, name: str, value: object) -> int:
        if type(value) is not int or not 0 <= value <= 5:
            raise ConfigurationError(f"Configuration key '{name}' must be an integer from 0 to 5.")
        return value

    def _require_string(self, name: str, value: object) -> str:
        if not isinstance(value, str) or not value:
            raise ConfigurationError(f"Configuration key '{name}' must be a non-empty string.")
        return value

    def _require_string_list(self, name: str, value: object) -> list[str]:
        if not isinstance(value, list):
            raise ConfigurationError(f"Configuration key '{name}' must be a list of strings.")
        return [self._require_string(name, item) for item in value]

    def _require_paths(self, value: object) -> list[str]:
        paths = self._require_string_list("paths", value)
        if not paths or any(not path.strip() for path in paths):
            raise ConfigurationError("Configuration key 'paths' must be a non-empty list of non-blank strings.")
        return paths

    def _require_find_rules(self, value: object) -> list[FindRule]:
        if not isinstance(value, list):
            raise ConfigurationError("Configuration key 'find_rules' must be a list.")
        rules: list[FindRule] = []
        rule_ids: set[str] = set()
        for index, item in enumerate(value):
            rule = self._require_find_rule(item, index)
            if rule.id in rule_ids:
                raise ConfigurationError(f"Duplicate find rule id '{rule.id}'.")
            rule_ids.add(rule.id)
            rules.append(rule)
        return rules

    def _require_find_rule(self, value: object, index: int) -> FindRule:
        label = f"find_rules[{index}]"
        if not isinstance(value, dict):
            raise ConfigurationError(f"Configuration key '{label}' must be a mapping.")
        unknown = set(value) - {"id", "title", "pattern", "target", "disable_lines", "whole_line", "enabled"}
        if unknown:
            fields = ", ".join(sorted(str(field) for field in unknown))
            raise ConfigurationError(f"Configuration key '{label}' contains unknown fields: {fields}.")

        rule_id = self._require_rule_label(f"{label}.id", value.get("id"))
        title = self._require_rule_label(f"find rule '{rule_id}'.title", value.get("title"))
        pattern_text = self._require_string(f"find rule '{rule_id}'.pattern", value.get("pattern"))
        target_text = self._require_string(f"find rule '{rule_id}'.target", value.get("target", "all"))
        disable_lines = self._require_bool(f"find rule '{rule_id}'.disable_lines", value.get("disable_lines", False))
        whole_line = self._require_bool(f"find rule '{rule_id}'.whole_line", value.get("whole_line", False))
        enabled = self._require_bool(f"find rule '{rule_id}'.enabled", value.get("enabled", True))

        try:
            target = FindTarget(target_text)
        except ValueError as error:
            raise ConfigurationError(f"find rule '{rule_id}': target must be comment, non_comment, or all.") from error
        try:
            pattern = re.compile(pattern_text)
        except re.error as error:
            raise ConfigurationError(f"find rule '{rule_id}': invalid regex: {error}") from error
        return FindRule(rule_id, title, pattern, target, disable_lines, whole_line, enabled)

    def _require_rule_label(self, name: str, value: object) -> str:
        text = self._require_string(name, value)
        if not text.strip() or len(text.splitlines()) != 1:
            raise ConfigurationError(f"Configuration key '{name}' must be non-blank and one line.")
        return text

    def _require_comment_types(self, name: str, value: object, split_commas: bool = False) -> set[CommentType]:
        if not isinstance(value, list):
            raise ConfigurationError(f"Configuration key '{name}' must be a list of enum names.")

        names: list[str] = []
        for item in value:
            text = self._require_string(name, item)
            if split_commas:
                names.extend(text.split(","))
            else:
                names.append(text)

        comment_types: set[CommentType] = set()
        for item in names:
            normalized = item.strip().lower()
            try:
                comment_types.add(CommentType(normalized))
            except ValueError as error:
                allowed = ", ".join(comment_type.value for comment_type in CommentType)
                raise ConfigurationError(
                    f"Configuration key '{name}' contains unsupported value '{item}'. " f"Allowed values: {allowed}."
                ) from error
        return comment_types
