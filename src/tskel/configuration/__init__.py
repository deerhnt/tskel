"""Public settings records, loader, and shared configuration helpers."""

from .loader import ConfigurationLoader
from .models import (
    DEFAULT_CONFIG_FILE,
    DEFAULT_JSON_LEVEL,
    DEFAULT_OUTPUT_FILE,
    DEFAULT_SEGMENT_DIR,
    JSON_LEVELS,
    OUTPUT_EXTENSIONS,
    CliOverrides,
    GeneratorConfig,
    Segment,
    default_output_file,
)
from .validation import ConfigurationError, validate_json_level

__all__ = [
    "DEFAULT_CONFIG_FILE",
    "DEFAULT_JSON_LEVEL",
    "DEFAULT_OUTPUT_FILE",
    "DEFAULT_SEGMENT_DIR",
    "JSON_LEVELS",
    "OUTPUT_EXTENSIONS",
    "CliOverrides",
    "ConfigurationError",
    "ConfigurationLoader",
    "GeneratorConfig",
    "Segment",
    "default_output_file",
    "validate_json_level",
]
