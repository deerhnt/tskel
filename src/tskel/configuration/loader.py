"""Build effective configuration in default, file, and CLI order."""

from pathlib import Path
import re

from ..extraction.content_filter import ContentQuery, parse_filter_query, parse_regexp_query
from . import validation
from .models import CliOverrides, GeneratorConfig, default_output_file
from .settings_file import read_settings_file


class ConfigurationLoader:
    """Loads safe YAML configuration and merges explicit CLI overrides."""

    def load(self, overrides: CliOverrides, cwd: str | None = None) -> GeneratorConfig:
        working_directory = Path(cwd or Path.cwd())
        values = read_settings_file(overrides.config, working_directory)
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
            config.title = validation.require_string("title", values["title"])
        if "quiet" in values:
            config.quiet = validation.require_bool("quiet", values["quiet"])
        if "format" in values:
            config.format = validation.require_format(values["format"])
        if "json_level" in values:
            config.json_level = validation.validate_json_level(values["json_level"])
        if "style" in values:
            config.style = validation.require_style(values["style"])
        if "paths" in values:
            config.paths = validation.require_paths(values["paths"])
        if "file" in values:
            config.file = validation.require_file(values["file"])
        if "segment" in values:
            config.segment = validation.require_segment_depth(values["segment"])
        if "segment_dir" in values:
            config.segment_dir = validation.require_string("segment_dir", values["segment_dir"])

    def _load_filter_settings(self, config: GeneratorConfig, values: dict[str, object]) -> None:
        """Apply YAML source filtering settings."""
        if "excludes" in values:
            config.excludes = validation.require_string_list("excludes", values["excludes"])
        if "globs" in values:
            config.globs = validation.require_string_list("globs", values["globs"])
        filters = validation.require_string_list("filters", values["filters"]) if "filters" in values else []
        regexps = validation.require_string_list("regexps", values["regexps"]) if "regexps" in values else []
        config.content_filters = self._parse_content_filters(filters, regexps)
        if "match_relation" in values:
            config.match_relation = validation.require_match_relation(values["match_relation"])
        if "disable_gitignore" in values:
            config.disable_gitignore = validation.require_bool("disable_gitignore", values["disable_gitignore"])
        if "disable_excludes_default" in values:
            config.disable_excludes_default = validation.require_bool(
                "disable_excludes_default", values["disable_excludes_default"]
            )

    def _load_extraction_settings(self, config: GeneratorConfig, values: dict[str, object]) -> None:
        """Apply YAML declaration, search, and relation settings."""
        if "public_only" in values:
            config.public_only = validation.require_bool("public_only", values["public_only"])
        if "lang" in values and values["lang"] is not None:
            config.lang = validation.require_string("lang", values["lang"])
        if "find_rules" in values:
            config.find_rules = validation.require_find_rules(values["find_rules"])
        if "relation" in values:
            config.relation = validation.require_relation(values["relation"])

    def _load_comment_settings(self, config: GeneratorConfig, value: object) -> None:
        settings = validation.require_settings_mapping("comment", value, {"enable", "scope"})
        if "enable" in settings:
            config.enable_comment = validation.require_bool("comment.enable", settings["enable"])
        if "scope" in settings:
            config.comment_scope = validation.require_comment_types("comment.scope", settings["scope"])

    def _load_comment_tag_settings(self, config: GeneratorConfig, value: object) -> None:
        settings = validation.require_settings_mapping("comment_tag", value, {"enable", "disable_lines"})
        if "enable" in settings:
            config.comment_tag_lines = validation.require_bool("comment_tag.enable", settings["enable"])
        if "disable_lines" in settings:
            config.comment_tag_disable_lines = validation.require_bool(
                "comment_tag.disable_lines", settings["disable_lines"]
            )

    def _apply_cli_overrides(self, config: GeneratorConfig, overrides: CliOverrides) -> None:
        if overrides.quiet is not None:
            config.quiet = overrides.quiet
        if overrides.color is not None:
            config.color = overrides.color
        if overrides.format is not None:
            config.format = validation.require_format(overrides.format)
            config.json_compact = overrides.json_compact
        if overrides.json_level is not None:
            config.json_level = validation.validate_json_level(overrides.json_level)
        if overrides.style is not None:
            config.style = validation.require_style(overrides.style)
        if overrides.paths is not None:
            config.paths = validation.require_paths(overrides.paths)
        if overrides.file is not None:
            config.file = "" if overrides.file in {"1", "true"} else overrides.file
        if overrides.segment is not None:
            config.segment = overrides.segment
            if config.file is None:
                config.file = ""
                config.file_auto_enabled = True
        if overrides.enable_comment is not None:
            config.enable_comment = overrides.enable_comment
        if overrides.comment_scope is not None:
            config.comment_scope = validation.require_comment_types(
                "comment_scope", overrides.comment_scope, split_commas=True
            )
        if overrides.excludes is not None:
            config.excludes.extend(overrides.excludes)
        if overrides.globs is not None:
            config.globs.extend(validation.require_string_list("globs", overrides.globs))
        if overrides.content_filters:
            config.content_filters += overrides.content_filters
        if overrides.match_relation is not None:
            config.match_relation = overrides.match_relation
        if overrides.disable_gitignore is not None:
            config.disable_gitignore = overrides.disable_gitignore
        if overrides.lang is not None:
            config.lang = overrides.lang
        if overrides.public_only is not None:
            config.public_only = overrides.public_only

    def _parse_content_filters(
        self, filters: list[str], regexps: list[str]
    ) -> tuple[ContentQuery, ...]:
        try:
            return tuple(parse_filter_query(value) for value in filters) + tuple(
                parse_regexp_query(value) for value in regexps
            )
        except (ValueError, re.error) as error:
            raise validation.ConfigurationError(f"Invalid content filter: {error}") from error
