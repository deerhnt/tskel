"""Discover and read the selected settings file."""

from pathlib import Path

import yaml

from .models import DEFAULT_CONFIG_FILE
from .validation import ConfigurationError


_SUPPORTED_KEYS = {
    "paths", "file", "quiet", "segment", "segment_dir", "comment", "comment_tag", "excludes", "globs",
    "filters", "regexps", "match_relation",
    "disable_gitignore", "disable_excludes_default", "public_only", "lang", "find_rules", "relation", "format", "style", "json_level", "title",
}


def read_settings_file(config_path: str | None, cwd: Path) -> dict[str, object]:
    """Find and read a settings mapping, checking its top-level keys."""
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
