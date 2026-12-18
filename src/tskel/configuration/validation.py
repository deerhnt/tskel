"""Validate configuration values and normalize nested settings."""

import re

from ..extraction.comment_extractor import CommentType
from ..extraction.find_rules import FindRule, FindTarget
from ..extraction.match_relation import MatchRelationMode, parse_match_relation
from ..language_handlers import STYLE_NAMES
from ..relation.relation_models import CLASS_RELATION_KINDS, RelationConfigure
from .models import JSON_LEVELS, OUTPUT_EXTENSIONS, Segment, normalize_segment


class ConfigurationError(ValueError):
    """Raised when YAML or CLI configuration cannot be validated."""



def validate_json_level(value: object) -> int:
    """Reject non-integers and levels outside the supported range."""
    if type(value) is not int or value not in JSON_LEVELS:
        raise ConfigurationError("json_level must be an integer from 1 to 5.")
    return value



def require_settings_mapping(name: str, value: object, allowed_keys: set[str]) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ConfigurationError(f"Configuration key '{name}' must be a mapping.")
    unknown_keys = set(value) - allowed_keys
    if unknown_keys:
        names = ", ".join(sorted(str(key) for key in unknown_keys))
        raise ConfigurationError(f"Unsupported configuration key(s) in '{name}': {names}.")
    return value



def require_file(value: object) -> str | None:
    """Normalize YAML output selection; an empty internal path requests the format default."""
    if value is False:
        return None
    if value is True:
        return ""
    if not isinstance(value, str) or not value:
        raise ConfigurationError("Configuration key 'file' must be a boolean or a non-empty filename.")
    return value


def require_format(value: object) -> str:
    if not isinstance(value, str) or value not in OUTPUT_EXTENSIONS:
        raise ConfigurationError("Configuration key 'format' must be one of: " + ", ".join(OUTPUT_EXTENSIONS) + ".")
    return value


def require_style(value: object) -> str:
    if not isinstance(value, str) or value not in STYLE_NAMES:
        raise ConfigurationError("Configuration key 'style' must be one of: " + ", ".join(STYLE_NAMES) + ".")
    return value


def require_bool(name: str, value: object) -> bool:
    if type(value) is not bool:
        raise ConfigurationError(f"Configuration key '{name}' must be a boolean.")
    return value


def require_segment_depth(value: object) -> Segment:
    """Require a numeric YAML depth before applying shared segment validation."""
    message = "Configuration key 'segment' must be an integer from 0 to 5."
    if type(value) is not int:
        raise ConfigurationError(message)
    try:
        return normalize_segment(value)
    except ValueError as error:
        raise ConfigurationError(message) from error


def require_string(name: str, value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ConfigurationError(f"Configuration key '{name}' must be a non-empty string.")
    return value


def require_string_list(name: str, value: object) -> list[str]:
    if not isinstance(value, list):
        raise ConfigurationError(f"Configuration key '{name}' must be a list of strings.")
    return [require_string(name, item) for item in value]


def require_paths(value: object) -> list[str]:
    paths = require_string_list("paths", value)
    if not paths or any(not path.strip() for path in paths):
        raise ConfigurationError("Configuration key 'paths' must be a non-empty list of non-blank strings.")
    return paths


def require_find_rules(value: object) -> list[FindRule]:
    if not isinstance(value, list):
        raise ConfigurationError("Configuration key 'find_rules' must be a list.")
    rules: list[FindRule] = []
    rule_ids: set[str] = set()
    for index, item in enumerate(value):
        rule = _require_find_rule(item, index)
        if rule.id in rule_ids:
            raise ConfigurationError(f"Duplicate find rule id '{rule.id}'.")
        rule_ids.add(rule.id)
        rules.append(rule)
    return rules


def _require_find_rule(value: object, index: int) -> FindRule:
    label = f"find_rules[{index}]"
    if not isinstance(value, dict):
        raise ConfigurationError(f"Configuration key '{label}' must be a mapping.")
    unknown = set(value) - {"id", "title", "pattern", "target", "disable_lines", "whole_line", "enabled"}
    if unknown:
        fields = ", ".join(sorted(str(field) for field in unknown))
        raise ConfigurationError(f"Configuration key '{label}' contains unknown fields: {fields}.")

    rule_id = _require_rule_label(f"{label}.id", value.get("id"))
    title = _require_rule_label(f"find rule '{rule_id}'.title", value.get("title"))
    pattern_text = require_string(f"find rule '{rule_id}'.pattern", value.get("pattern"))
    target_text = require_string(f"find rule '{rule_id}'.target", value.get("target", "all"))
    disable_lines = require_bool(f"find rule '{rule_id}'.disable_lines", value.get("disable_lines", False))
    whole_line = require_bool(f"find rule '{rule_id}'.whole_line", value.get("whole_line", False))
    enabled = require_bool(f"find rule '{rule_id}'.enabled", value.get("enabled", True))

    try:
        target = FindTarget(target_text)
    except ValueError as error:
        raise ConfigurationError(f"find rule '{rule_id}': target must be comment, non_comment, or all.") from error
    try:
        pattern = re.compile(pattern_text)
    except re.error as error:
        raise ConfigurationError(f"find rule '{rule_id}': invalid regex: {error}") from error
    return FindRule(rule_id, title, pattern, target, disable_lines, whole_line, enabled)


def _require_rule_label(name: str, value: object) -> str:
    text = require_string(name, value)
    if not text.strip() or len(text.splitlines()) != 1:
        raise ConfigurationError(f"Configuration key '{name}' must be non-blank and one line.")
    return text


def require_comment_types(name: str, value: object, split_commas: bool = False) -> set[CommentType]:
    if not isinstance(value, list):
        raise ConfigurationError(f"Configuration key '{name}' must be a list of enum names.")

    names: list[str] = []
    for item in value:
        text = require_string(name, item)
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



def require_relation(value: object) -> RelationConfigure:
    """Validate every relation option, including options under disabled sections."""
    settings = require_settings_mapping(
        "relation", value, {"enable", "include_import", "class"},
    )
    defaults = RelationConfigure()
    classes = require_settings_mapping("relation.class", settings.get("class", {}), set(CLASS_RELATION_KINDS))
    kinds = frozenset(
        kind for kind in CLASS_RELATION_KINDS
        if require_bool(f"relation.class.{kind}", classes.get(kind, kind in defaults.class_kinds))
    )
    return RelationConfigure(
        enable=require_bool("relation.enable", settings.get("enable", defaults.enable)),
        include_import=require_bool(
            "relation.include_import", settings.get("include_import", defaults.include_import),
        ),
        class_kinds=kinds,
    )


def require_match_relation(value: object) -> frozenset[MatchRelationMode]:
    """Validate YAML match_relation as a direction string or list of direction strings."""
    if isinstance(value, str):
        raw = value
    elif isinstance(value, list):
        items = require_string_list("match_relation", value)
        if not items:
            raise ConfigurationError("Configuration key 'match_relation' must not be empty.")
        raw = ",".join(items)
    else:
        raise ConfigurationError("Configuration key 'match_relation' must be a string or list of strings.")
    try:
        return parse_match_relation(raw)
    except ValueError as error:
        raise ConfigurationError(f"Configuration key 'match_relation': {error}.") from error
