"""Verify content filtering through the public CLI generation boundary."""

import argparse

import pytest

from tskel import generate_from_args
from tskel.arguments import parse_configuration
from tskel.configuration import ConfigurationError, ConfigurationLoader, CliOverrides
from tskel.extensions import ExtractionTransform


# Request: "Add the new --filter as a content filter." -> Test: matching files are retained.
def test_filter_keeps_matching_file_with_normal_output(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    matching = tmp_path / "matching.py"
    matching.write_text("class AbcClass:\n    def other(self): pass\n", encoding="utf-8")
    rejected = tmp_path / "rejected.py"
    rejected.write_text("class OtherClass:\n    def visible(self): pass\n", encoding="utf-8")

    result = generate_from_args([".", "--filter", "abcclass"])

    assert result.processed_file_count == 1
    assert "matching.py" in result.document
    assert "other" in result.document
    assert "rejected.py" not in result.document


# Request: "Search class names, method names, and comment text." -> Test: each target qualifies a file.
@pytest.mark.parametrize(
    ("source", "filter_value"),
    [
        ("class AbcClass: pass\n", "abcclass"),
        ("class Selected:\n    def loadItem(self): pass\n", "item"),
        ("# Handles ABC data\nclass Selected: pass\n", "abc"),
        ('def abc_global(): pass\n', "abc_global"),
    ],
)
def test_filter_searches_supported_content(tmp_path, monkeypatch, source, filter_value):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "selected.py").write_text(source, encoding="utf-8")
    (tmp_path / "other.py").write_text("class Other: pass\n", encoding="utf-8")

    result = generate_from_args([".", "--filter", filter_value])

    assert result.processed_file_count == 1
    assert result.class_names == (["AbcClass"] if "AbcClass" in source else
                                  (["Selected"] if "Selected" in source else []))


# Request: "Support /regex/ and --regexp, -e." -> Test: regex forms and aliases.
@pytest.mark.parametrize(
    "option",
    [
        ["--filter", "/abc.test/i"],
        ["--regexp", "(abc|xyz)"],
        ["-e", "(abc|xyz)"],
    ],
)
def test_filter_accepts_regex_forms(tmp_path, monkeypatch, option):
    monkeypatch.chdir(tmp_path)
    comment = "# ABC-test" if option == ["--filter", "/abc.test/i"] else "# abc-test"
    (tmp_path / "selected.py").write_text(f"{comment}\nclass Selected: pass\n", encoding="utf-8")

    result = generate_from_args(["."] + option)

    assert result.processed_file_count == 1


# Request: "Repeated options combine as OR alternatives." -> Test: mixed options keep one matching file.
def test_filter_combines_repeated_forms_with_or(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "selected.py").write_text("class Selected:\n    def xyzMethod(self): pass\n", encoding="utf-8")
    (tmp_path / "other.py").write_text("class Other: pass\n", encoding="utf-8")

    result = generate_from_args([".", "--filter", "missing", "-e", "(abc|xyz)"])

    assert result.processed_file_count == 1
    assert result.class_names == ["Selected"]


# Request: "Content filtering does not follow display settings." -> Test: hidden comments still qualify.
def test_filter_searches_comments_when_comments_are_hidden(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "selected.py").write_text("# hidden abc marker\nclass Selected: pass\n", encoding="utf-8")

    result = generate_from_args([".", "--comment=0", "--filter", "abc"])

    assert result.processed_file_count == 1
    assert "hidden abc marker" not in result.document


# Request: "Do not search paths, strings, or local function names." -> Test: only supported values qualify.
@pytest.mark.parametrize(
    ("filename", "source"),
    [
        ("abc_path.py", "class Selected: pass\n"),
        ("selected.py", 'value = "abc"\n'),
        ("selected.py", "def outer():\n    def abc_local(): pass\n"),
    ],
)
def test_filter_ignores_unsupported_text(tmp_path, monkeypatch, filename, source):
    monkeypatch.chdir(tmp_path)
    (tmp_path / filename).write_text(source, encoding="utf-8")

    result = generate_from_args([".", "--filter", "abc"])

    assert result.processed_file_count == 0
    assert not result.document


# Request: "Invalid regular expressions fail as argument errors." -> Test: malformed and flagged forms fail.
@pytest.mark.parametrize("option", [
    ["--filter", "/(/"],
    ["--filter", "/abc/m"],
    ["--regexp", "("],
    ["-e", ""],
    ["--filter", ""],
])
def test_filter_rejects_invalid_regex(option):
    with pytest.raises(argparse.ArgumentError):
        parse_configuration(option)


# Request: "Preserve normal output behavior for every format." -> Test: matching files render in each format.
@pytest.mark.parametrize("output_format", ["text", "json", "mermaid", "plantuml"])
def test_filter_preserves_output_formats(tmp_path, monkeypatch, output_format):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "selected.py").write_text("class AbcClass: pass\n", encoding="utf-8")
    (tmp_path / "other.py").write_text("class Other: pass\n", encoding="utf-8")

    result = generate_from_args([".", "--filter", "abc", "--format", output_format])

    assert result.processed_file_count == 1
    assert result.class_names == ["AbcClass"]
    if output_format == "json":
        assert '"path": "selected.py"' in result.document
        assert '"Other"' not in result.document
    else:
        assert "AbcClass" in result.document
        assert "Other" not in result.document


# Request: "Keep matching files through segmentation and reports." -> Test: rejected files do not create partitions.
def test_filter_applies_before_segmentation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "matching.py").write_text("class AbcClass: pass\n", encoding="utf-8")
    (tmp_path / "other.py").write_text("class OtherClass: pass\n", encoding="utf-8")

    result = generate_from_args([".", "--filter", "abc", "--segment=file"])

    assert result.processed_file_count == 1
    assert [partition.relative_path for partition in result.partitions] == ["matching.py.txt"]


# Request: "Preserve content matching independently of output extensions." -> Test: transforms cannot retain rejected files.
def test_extraction_transform_cannot_override_content_filter(tmp_path, monkeypatch):
    class ForceMatch(ExtractionTransform):
        def transform(self, parsed, result):
            result.content_matches = True
            return result

    monkeypatch.chdir(tmp_path)
    (tmp_path / "other.py").write_text("class Other: pass\n", encoding="utf-8")

    result = generate_from_args([".", "--filter", "abc"], extraction_transform=ForceMatch())

    assert result.processed_file_count == 0


# Request: "--filter and --regexp are not CLI-only." -> Test: YAML filters and regexps select files.
def test_yaml_content_filters_are_supported_and_cli_appends(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "selected.py").write_text("class RepoService: pass\n", encoding="utf-8")
    (tmp_path / "other.py").write_text("class Other: pass\n", encoding="utf-8")
    (tmp_path / "settings.yaml").write_text(
        'filters: ["missing"]\nregexps: ["Repo"]\n',
        encoding="utf-8",
    )

    result = generate_from_args([".", "--config", "settings.yaml", "--filter", "other"])

    assert result.processed_file_count == 2


@pytest.mark.parametrize("content", ['filters: [""]\n', 'filters: ["/(/"]\n', 'regexps: ["("]\n'])
def test_yaml_rejects_invalid_content_filters(tmp_path, content):
    path = tmp_path / "settings.yaml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ConfigurationError, match="filters|regexps|content filter"):
        ConfigurationLoader().load(CliOverrides(config=str(path)))
