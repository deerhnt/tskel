"""Verify --match-relation expansion through CLI, YAML, and sample projects."""

import argparse
from pathlib import Path

import pytest

from tskel import generate_from_args
from tskel.arguments import parse_configuration
from tskel.configuration import ConfigurationError
from tskel.extraction.match_relation import MatchRelationMode


_EXAMPLES_ROOT = Path(__file__).resolve().parent.parent / "examples" / "match_relation"


def test_cli_parses_match_relation_variants():
    assert parse_configuration(["."]).match_relation == frozenset()
    assert parse_configuration([".", "--match-relation"]).match_relation == frozenset(
        {MatchRelationMode.CALLEE, MatchRelationMode.CALLER}
    )
    assert parse_configuration([".", "--match-relation=callee"]).match_relation == frozenset(
        {MatchRelationMode.CALLEE}
    )
    assert parse_configuration([".", "--match-relation=CALLER"]).match_relation == frozenset(
        {MatchRelationMode.CALLER}
    )
    assert parse_configuration([".", "--match-relation=callee,caller"]).match_relation == frozenset(
        {MatchRelationMode.CALLEE, MatchRelationMode.CALLER}
    )
    assert parse_configuration([".", "--match-relation=all"]).match_relation == frozenset(
        {MatchRelationMode.CALLEE, MatchRelationMode.CALLER}
    )
    assert parse_configuration(["--match-relation", "--", "."]).match_relation == frozenset(
        {MatchRelationMode.CALLEE, MatchRelationMode.CALLER}
    )


@pytest.mark.parametrize("bad_value", ["", " ", "unknown", "callee,", ",caller", "callee,bad"])
def test_cli_rejects_invalid_match_relation_values(bad_value):
    with pytest.raises(argparse.ArgumentError):
        parse_configuration([".", f"--match-relation={bad_value}"])


def test_yaml_match_relation_and_cli_override(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / "tskel.yaml"
    config_file.write_text("filters:\n  - OrderService\nmatch_relation:\n  - callee\n", encoding="utf-8")

    from_yaml = parse_configuration(["."])
    assert from_yaml.match_relation == frozenset({MatchRelationMode.CALLEE})

    overridden = parse_configuration([".", "--match-relation=caller"])
    assert overridden.match_relation == frozenset({MatchRelationMode.CALLER})


def test_yaml_rejects_invalid_match_relation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tskel.yaml").write_text("match_relation: invalid\n", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        parse_configuration(["."])


def test_python_sample_match_relation_modes():
    python_dir = str(_EXAMPLES_ROOT / "python")

    seed_only = generate_from_args([python_dir, "--match=OrderService"])
    assert set(seed_only.class_names) == {"OrderService"}

    callees = generate_from_args([python_dir, "--match=OrderService", "--match-relation=callee"])
    assert set(callees.class_names) == {"OrderService", "BaseService", "OrderRepository", "AuditLogger"}
    assert "DbClient" not in callees.class_names
    assert "UnrelatedHelper" not in callees.class_names

    callers = generate_from_args([python_dir, "--match=OrderService", "--match-relation=caller"])
    assert set(callers.class_names) == {"OrderService", "OrderController"}

    bare_default = generate_from_args([python_dir, "--match=OrderService", "--match-relation"])
    explicit_all = generate_from_args([python_dir, "--match=OrderService", "--match-relation=all"])
    expected_all = {"OrderService", "BaseService", "OrderRepository", "AuditLogger", "OrderController"}
    assert set(bare_default.class_names) == expected_all
    assert set(explicit_all.class_names) == expected_all
    assert "DbClient" not in bare_default.class_names
    assert "UnrelatedHelper" not in bare_default.class_names


def test_typescript_sample_match_relation_modes():
    ts_dir = str(_EXAMPLES_ROOT / "typescript")

    callees = generate_from_args([ts_dir, "--match=OrderService", "--match-relation=callee"])
    assert set(callees.class_names) == {"OrderService", "BaseService", "OrderRepository"}

    callers = generate_from_args([ts_dir, "--match=OrderService", "--match-relation=caller"])
    assert set(callers.class_names) == {"OrderService", "OrderController"}

    bare = generate_from_args([ts_dir, "--match=OrderService", "--match-relation"])
    assert set(bare.class_names) == {"OrderService", "BaseService", "OrderRepository", "OrderController"}
    assert "UnrelatedHelper" not in bare.class_names


def test_yaml_sample_settings():
    repo_root = _EXAMPLES_ROOT.parent.parent
    result = generate_from_args(["--config", str(_EXAMPLES_ROOT / "settings.yaml"), str(repo_root / "examples/match_relation/python")])
    assert set(result.class_names) == {
        "OrderService", "BaseService", "OrderRepository", "AuditLogger", "OrderController",
    }


def test_match_relation_keeps_inline_relation_output_disabled_by_default():
    python_dir = str(_EXAMPLES_ROOT / "python")
    result = generate_from_args([python_dir, "--match=OrderService", "--match-relation=callee"])
    assert "new OrderRepository" not in result.document
    assert "[OrderRepository References]" not in result.document


def test_match_relation_without_match_is_noop(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.py").write_text("class Alpha: pass\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("class Beta: pass\n", encoding="utf-8")

    result = generate_from_args([".", "--match-relation"])
    assert set(result.class_names) == {"Alpha", "Beta"}


def test_match_relation_skips_parse_errors_when_relation_display_disabled(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "repo.py").write_text("class Repo:\n    def save(self): pass\n", encoding="utf-8")
    (tmp_path / "service.py").write_text(
        "from repo import Repo\nclass Service:\n    def run(self):\n        Repo()\n",
        encoding="utf-8",
    )
    (tmp_path / "broken.py").write_text("class Broken(\n", encoding="utf-8")

    result = generate_from_args([".", "--match=Service", "--match-relation=callee"])
    assert set(result.class_names) == {"Service", "Repo"}


def test_match_relation_respects_path_filters_and_output_formats():
    python_dir = str(_EXAMPLES_ROOT / "python")

    excluded = generate_from_args([
        python_dir, "--exclude", "audit_logger", "--match=OrderService", "--match-relation=callee",
    ])
    assert "AuditLogger" not in excluded.class_names
    assert set(excluded.class_names) == {"OrderService", "BaseService", "OrderRepository"}

    for fmt in ("json", "mermaid", "plantuml"):
        formatted = generate_from_args([python_dir, "--match=OrderService", "--match-relation=callee", "--format", fmt])
        assert set(formatted.class_names) == {"OrderService", "BaseService", "OrderRepository", "AuditLogger"}
        assert "OrderRepository" in formatted.document
