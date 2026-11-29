"""Verify pytest test-level selection using the project configuration."""

from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
DETAILED_CASES = [
    "tests/test_output_formats.py::test_cli_file_enabled_values_select_default_filename[True-true-text-txt-## source.py]",
    "tests/test_output_formats.py::test_file_selects_output_destination[display-mermaid-mmd-classDiagram]",
    "tests/test_output_formats.py::test_cli_file_enabled_values_select_default_filename[False-true-text-txt-## source.py]",
    "tests/test_output_formats.py::test_cli_summary_shows_selected_settings_with_bottom_blank_line[file-mermaid]",
    "tests/test_language_styles.py::test_forced_style_is_shared_across_formats[java-str save(int value)-text]",
    "tests/test_cli_encoding.py::test_redirected_document_preserves_unicode[True-json]",
    "tests/extend_test/test_parsing_analysis_output_examples.py::test_sample_runs_from_another_directory[read_json-Classes: Base, Calculator]",
    "tests/extend_test/test_cli_extension_examples.py::test_extension_sample_help[custom_output]",
    "tests/extend_test/test_cli_extension_examples.py::test_extension_sample_help[forward_cli_options]",
    "tests/test_cli.py::TestTskelCli::test_find_rules_support_language_comment_types",
    "tests/test_cli.py::TestTskelCli::test_public_only_rejects_values_and_negative_flags",
    "tests/test_cli.py::TestTskelCli::test_public_only_filters_additional_languages",
    "tests/test_cli.py::TestTskelCli::test_gitignore_additional_option_combinations",
    "tests/test_cli.py::TestTskelCli::test_comment_argument_overrides_yaml_enable",
    "tests/test_output_formats.py::test_cli_selects_diagram[plantuml-@startuml-puml]",
]


# Request: "Run normal tests by default ... allow explicit detailed-only ... runs."
def test_detailed_case_requires_explicit_marker_selection() -> None:
    """Check that an explicit node alone does not bypass the default test level."""
    command = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"]
    single = subprocess.run([*command, DETAILED_CASES[0]], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert single.returncode == 5, single.stdout + single.stderr
    assert "1 deselected" in single.stdout

    command.extend(DETAILED_CASES)
    default = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert default.returncode == 5, default.stdout + default.stderr
    assert f"{len(DETAILED_CASES)} deselected" in default.stdout

    detailed = subprocess.run([*command, "-m", "detailed"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert detailed.returncode == 0, detailed.stdout + detailed.stderr
    assert {line for line in detailed.stdout.splitlines() if "::" in line} == set(DETAILED_CASES)
