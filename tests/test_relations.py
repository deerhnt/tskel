# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
"""Verify configurable, evidence-based relation output.

Run: python -m pytest tests/test_relations.py -q
Select cases: python -m pytest tests/test_relations.py -q -k unknown
"""

from pathlib import Path
from dataclasses import fields
import os
import subprocess
import sys

import pytest
import yaml

from tskel import ContextGenerator
from tskel import GeneratorConfig, create_generator
from tskel.configuration import CliOverrides, ConfigurationError, ConfigurationLoader
from tskel.language_handlers import create_default_handlers
from tskel.relation.relation_extractor import RelationExtractor
from tskel.relation.relation_resolver import RelationResolver
from tskel.relation.relation_models import CLASS_RELATION_KINDS, RelationConfigure


def _config(tmp_path: Path, relation: dict):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump({"relation": relation}), encoding="utf-8")
    return ConfigurationLoader().load(CliOverrides(config=str(path)))


def _document(tmp_path: Path, source: str, relation: dict, suffix: str = ".js") -> str:
    path = tmp_path / ("source" + suffix)
    path.write_bytes(source.encode("utf-8"))
    settings = _config(tmp_path, relation)
    return create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation)).generate([str(path)])


def _resolved(source: str, suffix: str = ".js"):
    """Inspect real parser/resolver results independently of presentation labels."""
    extension = suffix.lstrip(".")
    handler = next(h for h in create_default_handlers() if h.extension == extension)
    raw = source.encode("utf-8")
    facts = RelationExtractor(handler).extract(handler.get_parser().parse(raw).root_node, raw)
    return RelationResolver().resolve([("source" + suffix, facts)])["source" + suffix]


def test_relation_settings_only_expose_output_controls() -> None:
    assert {field.name for field in fields(RelationConfigure)} == {
        "enable", "include_import", "class_kinds",
    }


def test_flat_class_options_control_each_category(tmp_path: Path) -> None:
    settings = _config(tmp_path, {"enable": True, "class": {
        "create_instance": False, "references": True, "call_instance": False, "call_static": True,
    }}).relation
    assert settings.class_kinds == frozenset({"references", "call_static"})


def test_call_options_are_disabled_by_default(tmp_path: Path) -> None:
    settings = _config(tmp_path, {"enable": True}).relation
    assert settings.class_kinds == frozenset({"create_instance", "references"})
    assert settings == RelationConfigure(enable=True)
    output = _document(tmp_path, _JS, {"enable": True})
    assert "new Client" in output
    assert "call validator.check" not in output
    assert "call service.process" not in output
    assert "call MathUtil.round" not in output


@pytest.mark.parametrize(("kind", "visible", "hidden", "caller"), [
    ("call_instance", "call service.save", "call Repo.ping", "client.ts: handle"),
    ("call_static", "call Repo.ping", "call service.save", "client.ts"),
])
def test_each_call_option_is_opt_in(tmp_path: Path, kind: str, visible: str, hidden: str, caller: str) -> None:
    target = tmp_path / "repo.ts"
    target.write_text('export class Repo { save() {} static ping() {} }', encoding="utf-8")
    source = tmp_path / "client.ts"
    source.write_text('import {Repo} from "./repo.ts"; function handle(service: Repo) { service.save(); } Repo.ping();', encoding="utf-8")
    paths = [str(source), str(target)]
    default_output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=RelationConfigure(enable=True))).generate(paths)
    assert "[Repo References]" not in default_output
    assert visible not in default_output
    settings = _config(tmp_path, {"enable": True, "class": {kind: True}}).relation
    assert settings.class_kinds == frozenset({"create_instance", "references", kind})
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings)).generate(paths)
    assert visible in output
    assert hidden not in output
    assert "[Repo References]\n" + caller in output


def test_relation_yaml_accepts_partial_settings(tmp_path: Path) -> None:
    settings = _config(tmp_path, {"enable": True, "include_import": False})
    assert settings.relation.enable
    assert not settings.relation.include_import


@pytest.mark.parametrize("relation", [
    {"enable": True},
    {"enable": True, "include_import": True},
    {"enable": True, "class": {}},
])
def test_relation_defaults_include_construction_and_association(tmp_path: Path, relation: dict) -> None:
    settings = _config(tmp_path, relation).relation
    assert settings.enable
    assert settings.include_import
    assert settings.class_kinds == frozenset({"create_instance", "references"})
    assert settings == RelationConfigure(enable=True)


def test_relation_master_switch_stays_disabled_by_default(tmp_path: Path) -> None:
    assert not _config(tmp_path, {}).relation.enable
    assert not RelationConfigure().enable


def test_relation_false_flags_override_enabled_defaults(tmp_path: Path) -> None:
    settings = _config(tmp_path, {
        "enable": True,
        "include_import": False,
    }).relation
    assert not settings.include_import
    assert settings.class_kinds == frozenset({"create_instance", "references"})


@pytest.mark.parametrize("relation", [
    {"enable": "false"}, {"enable": None}, {"unknown": True},
    {"include_import": 1},
    {"class": {"unknown": True}},
    {"class": {"call_static": "true"}},
])
def test_relation_yaml_rejects_invalid_settings(tmp_path: Path, relation: dict) -> None:
    with pytest.raises(ConfigurationError):
        _config(tmp_path, relation)


_JS = '''import {Repo} from "./repo.js";
export class Client {
  constructor(repo) { this.repo = repo; this.cache = new Cache(); }
  run(order, validator) { validator.check(order); MathUtil.round(1); }
}
class Cache {}
class MathUtil { static round(value) { return value; } }
function handle(service) { service.process(); }
const client = new Client(repo);
'''


@pytest.mark.parametrize("kind", ["create_instance", "references", "call_instance", "call_static"])
def test_all_four_patterns_have_independent_output(tmp_path: Path, kind: str) -> None:
    kinds = {name: name == kind for name in CLASS_RELATION_KINDS}
    options = {"enable": True, "class": kinds, "include_import": False}
    source = _JS.replace("constructor(repo)", "constructor(repo: Repo)")
    (tmp_path / "repo.js").write_text("export class Repo {}", encoding="utf-8")
    (tmp_path / "client.ts").write_text(source, encoding="utf-8")
    settings = _config(tmp_path, options).relation
    assert settings.class_kinds == frozenset({kind})
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings)).generate([str(tmp_path)])
    kinds[kind] = False
    filtered_settings = _config(tmp_path, options).relation
    assert not filtered_settings.class_kinds
    filtered = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=filtered_settings)).generate([str(tmp_path)])
    marker = {
        "references": "[Repo References]", "call_instance": "call validator.check",
        "create_instance": "new Cache", "call_static": "call MathUtil.round",
    }[kind]
    assert marker in output
    assert marker not in filtered


def test_runnable_example_covers_every_relation_pattern() -> None:
    project = Path(__file__).parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(project / "src") + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-m", "tskel.cli", "--config", "examples/relations/settings.yaml", "--style", "simple"],
        cwd=project, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    for marker in ('import {Repo}', 'export class Client:', 'export class Repo:',
                   'new Cache', 'new Client', 'new Repo',
                   'call validator.check', 'call service.save', 'call MathUtil.round',
                   '[Repo References]\nclient.js'):
        assert marker in result.stdout
    assert "### Relations" not in result.stdout
    assert "unknown" not in result.stdout
    assert "\nL1 " not in result.stdout
    constructor = result.stdout.split("constructor(repo)", 1)[1].split("[public] setRepo", 1)[0]
    assert "this.repo = repo" not in constructor
    assert "new Cache" in constructor
    setter = result.stdout.split("[public] setRepo(repo)", 1)[1].split("[public] run", 1)[0]
    assert "this.repo = repo" not in setter
    assert "new Cache" not in setter
    assert "export class TypedClient:" in result.stdout
    assert "this.repo = repo" not in result.stdout
    assert "->" not in result.stdout
    assert "typed-client.ts: TypedClient.constructor, TypedClient.setRepo, handleTyped" in result.stdout


def test_unknown_parameter_is_not_guessed_from_constructor_call_sites(tmp_path: Path) -> None:
    output = _document(tmp_path, _JS, {"enable": True, "class": {"call_instance": True}})
    assert "this.repo = repo" not in output
    assert "target class unknown" not in output
    assert "call service.process" in output
    storage = next(r for r in _resolved(_JS) if r.kind == "references")
    assert storage.target == "parameter: repo (target class unknown)"
    assert not storage.incoming
    assert "new " in output


def test_disabled_output_is_unchanged(tmp_path: Path) -> None:
    source = tmp_path / "source.js"
    source.write_text(_JS, encoding="utf-8")
    original = create_generator(GeneratorConfig(enable_comment=False, style="simple")).generate([str(source)])
    assert _document(tmp_path, _JS, {"enable": False}) == original


def test_hidden_imports_preserve_exports_without_line_numbers(tmp_path: Path) -> None:
    output = _document(tmp_path, _JS, {"enable": True, "include_import": False})
    assert "import " not in output
    assert "export " in output
    assert "L1 " not in output
    assert " = repo" not in output


def test_comments_strings_and_object_access_do_not_create_class_relations(tmp_path: Path) -> None:
    source = '// new Fake();\nconst text = "new Fake()";\nconst obj = {}; obj.run(); console.log(text);\n'
    output = _document(tmp_path, source, {"enable": True, "class": {"call_instance": True, "call_static": True}})
    assert "### Relations" not in output
    assert not _resolved(source)


def test_same_file_python_call_requires_a_class_binding(tmp_path: Path) -> None:
    source = 'class Cache: pass\nclass Client:\n def __init__(self):\n  self.cache = Cache()\n  self.other = factory()\n'
    output = _document(tmp_path, source, {"enable": True}, ".py")
    assert "new Cache" in output
    assert "__init__(self)\n   new Cache" in output
    assert "new factory" not in output


def test_selected_file_import_resolves_without_reading_excluded_files(tmp_path: Path) -> None:
    (tmp_path / "repo.js").write_text("export class Repo {}", encoding="utf-8")
    source = tmp_path / "client.js"
    source.write_text('import {Repo as Storage} from "./repo.js";\nclass Client { constructor() { this.repo = new Storage(); } }', encoding="utf-8")
    settings = _config(tmp_path, {"enable": True, "include_import": False})
    generator = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation))
    output = generator.generate([str(source), str(tmp_path / "repo.js")])
    assert "[Repo References]\nclient.js" in output
    assert "import " not in output
    excluded = generator.generate([str(source)])
    assert "[Repo References]" not in excluded
    assert "new Storage" in excluded
    assert "declaration not resolved" not in excluded


def test_segmented_relations_match_whole_document(tmp_path: Path) -> None:
    source = tmp_path / "source.js"
    source.write_text(_JS, encoding="utf-8")
    settings = _config(tmp_path, {"enable": True})
    generator = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation))
    whole = generator.generate_with_report([str(source)])
    segments = generator.generate_with_report([str(source)], segment=1)
    assert segments.partitions[0].document == whole.document
    assert "### Relations" not in segments.document
    assert whole.class_names == segments.class_names
    assert whole.total_size_bytes == source.stat().st_size


def test_relations_reject_parse_errors(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="source.js.*relation"):
        _document(tmp_path, "class {", {"enable": True})


@pytest.mark.parametrize(("suffix", "source"), [
    (".js", 'import {Repo} from "repo";'), (".ts", 'import {Repo} from "repo";'),
    (".tsx", 'import {Repo} from "repo";'), (".py", 'from repo import Repo'),
    (".php", '<?php use App\\Repo;'), (".java", 'import app.Repo; class Client {}'),
    (".c", '#include "repo.h"\n'), (".cpp", '#include "repo.hpp"\n'),
    (".cs", 'using App; class Client {}'), (".ex", 'alias App.Repo\n'),
    (".go", 'package main\nimport "repo"\n'), (".kt", 'import app.Repo\n'),
    (".lua", 'local repo = require("repo")\n'), (".rb", 'require "repo"\n'),
    (".rs", 'use app::Repo;'), (".scala", 'import app.Repo\n'),
    (".swift", 'import Repo\n'), (".css", '@import "repo.css";'),
])
def test_import_evidence_for_each_applicable_grammar(suffix: str, source: str) -> None:
    handler = next(h for h in create_default_handlers() if suffix in h.file_extensions)
    raw = source.encode()
    root = handler.get_parser().parse(raw).root_node
    assert not root.has_error
    assert any(fact.kind == "import" for fact in RelationExtractor(handler).extract(root, raw))


@pytest.mark.parametrize(("suffix", "source"), [
    (".js", 'class Client { set(repo) { this.repo = repo; } }'),
    (".ts", 'class Client { set(repo: Repo) { this.repo = repo; } }'),
    (".tsx", 'class Client { set(repo: Repo) { this.repo = repo; } }'),
    (".py", 'class Client:\n def set(self, repo: Repo):\n  self.repo = repo\n'),
    (".php", '<?php class Client { function set(Repo $repo) { $this->repo = $repo; } }'),
    (".java", 'class Client { void set(Repo repo) { this.repo = repo; } }'),
    (".cpp", 'class Client { void set(Repo* repo) { this->repo = repo; } };'),
    (".cs", 'class Client { void Set(Repo repo) { this.repo = repo; } }'),
    (".kt", 'class Client {\n fun set(repo: Repo) {\n this.repo = repo\n }\n}\n'),
    (".rb", 'class Client\n def set(repo)\n @repo = repo\n end\nend\n'),
    (".scala", 'class Client { def set(repo: Repo) = { this.repo = repo } }'),
    (".swift", 'class Client { func set(repo: Repo) { self.repo = repo } }'),
])
def test_class_storage_evidence_across_grammars(tmp_path: Path, suffix: str, source: str) -> None:
    output = _document(tmp_path, source, {"enable": True}, suffix)
    assert " = repo" not in output
    assert output.count(" = repo") == 0
    assert {r.kind for r in _resolved(source, suffix)} >= {
        "references",
    }


def test_untyped_binding_named_after_class_stays_unknown(tmp_path: Path) -> None:
    source = 'class Repo {}\nclass Client { set(Repo) { this.repo = Repo; } }'
    output = _document(tmp_path, source, {"enable": True})
    assert "this.repo = Repo" not in output
    assert "target class unknown" not in output
    assert next(r for r in _resolved(source) if r.kind == "references").target == "parameter: Repo (target class unknown)"


def test_local_object_shadowing_a_class_is_not_a_static_call(tmp_path: Path) -> None:
    source = 'class Utility {}\nfunction run() { const Utility = {}; Utility.call(); }'
    output = _document(tmp_path, source, {"enable": True, "class": {"call_instance": True, "call_static": True}})
    assert "call Utility.call" not in output


@pytest.mark.parametrize(("suffix", "source"), [
    (".kt", 'class Cache {}\nclass Client {\n fun run() {\n this.cache = Cache()\n }\n}\n'),
    (".scala", 'class Cache {}\nclass Client { def run() = { this.cache = new Cache() } }'),
    (".swift", 'class Cache {}\nclass Client { func run() { self.cache = Cache() } }'),
    (".rb", 'class Cache\nend\nclass Client\n def run\n @cache = Cache.new\n end\nend\n'),
])
def test_construction_grammar_variants(tmp_path: Path, suffix: str, source: str) -> None:
    output = _document(tmp_path, source, {"enable": True}, suffix)
    assert output.count("new Cache") == 1
    assert {r.kind for r in _resolved(source, suffix)} >= {
        "create_instance",
    }


@pytest.mark.parametrize(("suffix", "source"), [
    (".go", 'package main\ntype Client struct { repo *Repo }\ntype Repo struct {}\nfunc (c *Client) Set(repo *Repo) { c.repo = repo }\n'),
    (".rs", 'struct Repo {}\nstruct Client { repo: Repo }\nimpl Client { fn set(&mut self, repo: Repo) { self.repo = repo; } }'),
])
def test_external_methods_retain_their_declared_owner(tmp_path: Path, suffix: str, source: str) -> None:
    output = _document(tmp_path, source, {"enable": True}, suffix)
    assert " = repo" not in output
    assert all(r.source.startswith("Client.") for r in _resolved(source, suffix)
               if r.kind == "references")


def test_distinct_same_line_constructions_are_not_deduplicated(tmp_path: Path) -> None:
    output = _document(tmp_path, 'class Repo {}\nnew Repo(); new Repo();', {"enable": True})
    assert output.count("new Repo") == 2


@pytest.mark.parametrize("source", [
    'class Repo {}\nfunction run(Repo) { Repo(); }',
    'class Repo {}\nfunction run() { const Repo = factory; Repo(); }',
])
def test_shadowed_callable_is_not_a_proven_constructor(tmp_path: Path, source: str) -> None:
    output = _document(tmp_path, source, {"enable": True})
    assert "new Repo" not in output


def test_named_export_alias_resolves_to_the_original_class(tmp_path: Path) -> None:
    (tmp_path / "repo.js").write_text('class Repo {}\nexport {Repo as Storage};', encoding="utf-8")
    source = tmp_path / "client.js"
    source.write_text('import {Storage} from "./repo.js"; new Storage();', encoding="utf-8")
    settings = _config(tmp_path, {"enable": True})
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation)).generate([str(source), str(tmp_path / "repo.js")])
    assert "[Repo References]\nclient.js" in output


def test_namespace_import_resolves_an_explicit_constructor(tmp_path: Path) -> None:
    (tmp_path / "repo.js").write_text('export class Repo {}', encoding="utf-8")
    source = tmp_path / "client.js"
    source.write_text('import * as storage from "./repo.js"; new storage.Repo();', encoding="utf-8")
    settings = _config(tmp_path, {"enable": True})
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation)).generate([str(source), str(tmp_path / "repo.js")])
    assert "[Repo References]\nclient.js" in output


def test_reexports_resolve_with_cycle_protection(tmp_path: Path) -> None:
    (tmp_path / "repo.js").write_text('export class Repo {}', encoding="utf-8")
    (tmp_path / "bridge.js").write_text('export {Repo as Storage} from "./repo.js";', encoding="utf-8")
    (tmp_path / "client.js").write_text('import {Storage} from "./bridge.js"; new Storage();', encoding="utf-8")
    settings = _config(tmp_path, {"enable": True})
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation)).generate([str(tmp_path)])
    assert "[Repo References]\nclient.js" in output
    (tmp_path / "bridge.js").write_text('export {Storage} from "./bridge.js";', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation)).generate([str(tmp_path)])
    assert "new Storage" in output
    assert "[Repo References]" not in output


@pytest.mark.parametrize("enabled", [True, False])
def test_explicit_python_exports_are_always_included(tmp_path: Path, enabled: bool) -> None:
    source = 'class Repo: pass\n__all__ = ["Repo"]\n'
    assert "export class Repo:" in _document(tmp_path, source, {"enable": enabled}, ".py")


@pytest.mark.parametrize(("suffix", "source"), [
    (".py", 'class Client:\n def run(self, validator):\n  validator.check()\n'),
    (".php", '<?php class Client { function run(Validator $validator) { $validator->check(); } }'),
    (".java", 'class Client { void run(Validator validator) { validator.check(); } }'),
    (".cpp", 'class Client { void run(Validator* validator) { validator->check(); } };'),
    (".cs", 'class Client { void Run(Validator validator) { validator.Check(); } }'),
    (".kt", 'class Client {\n fun run(validator: Validator) {\n validator.check()\n }\n}\n'),
    (".rb", 'class Client\n def run(validator)\n validator.check\n end\nend\n'),
    (".scala", 'class Client { def run(validator: Validator) = { validator.check() } }'),
    (".swift", 'class Client { func run(validator: Validator) { validator.check() } }'),
])
def test_temporary_collaborators_across_grammars(tmp_path: Path, suffix: str, source: str) -> None:
    output = _document(tmp_path, source, {"enable": True, "class": {"call_instance": True}}, suffix)
    assert "call validator." in output
    assert output.count("call validator.") == 1
    assert {r.kind for r in _resolved(source, suffix)} >= {
        "call_instance",
    }


def test_retained_parameter_is_not_reported_as_temporary(tmp_path: Path) -> None:
    output = _document(tmp_path, 'class Client { run(repo) { repo.save(); this.repo = repo; } }', {"enable": True, "class": {"call_instance": True}})
    assert " = repo" not in output
    assert "call repo.save" not in output
    assert not any(r.kind == "call_instance" for r in _resolved(
        'class Client { run(repo) { repo.save(); this.repo = repo; } }'))


def test_nested_class_is_not_visible_outside_its_lexical_scope(tmp_path: Path) -> None:
    source = 'function make() { class Repo {} return new Repo(); }\nfunction other() { Repo(); }'
    output = _document(tmp_path, source, {"enable": True})
    assert "new Repo" in output
    assert any(r.target == "source.js::make.Repo" for r in _resolved(source))
    assert not any(r.source == "other" for r in _resolved(source))


def test_global_rebinding_does_not_resolve_to_an_earlier_class(tmp_path: Path) -> None:
    source = 'class Utility {}\nUtility = {}; Utility.call();'
    assert "call Utility.call" not in _document(tmp_path, source, {"enable": True, "class": {"call_instance": True, "call_static": True}})


@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_original_unicode_source_locations_are_retained(tmp_path: Path, newline: str) -> None:
    source = '// café\nclass Repo {}\nnew Repo();\n'.replace("\n", newline)
    output = _document(tmp_path, source, {"enable": True})
    assert "\nnew Repo" in output
    assert "L3" not in output
    creation = next(r for r in _resolved(source) if r.kind == "create_instance")
    assert creation.line == 3
    assert creation.start_byte == source.encode("utf-8").index(b"new Repo")


@pytest.mark.parametrize("mode", ["print", "file", "segment"])
def test_cli_relation_output_modes(tmp_path: Path, mode: str) -> None:
    source = tmp_path / "source.js"
    source.write_text(_JS, encoding="utf-8")
    _config(tmp_path, {"enable": True})
    arguments = [str(source), "--config", str(tmp_path / "settings.yaml")]
    arguments += [] if mode == "print" else ["--file", str(tmp_path / "index.txt")]
    if mode == "segment":
        arguments += ["--segment", "1"]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).parents[1] / "src") + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run([sys.executable, "-m", "tskel.cli", *arguments], cwd=tmp_path,
                            env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    if mode == "print":
        assert "new Client" in result.stdout
        assert "### Relations" not in result.stdout
        assert not (tmp_path / "index.txt").exists()
    else:
        output = tmp_path / (".tskel/_root.txt" if mode == "segment" else "index.txt")
        assert "new Client" in output.read_text(encoding="utf-8")
        assert "### Relations" not in output.read_text(encoding="utf-8")


@pytest.mark.parametrize(("suffix", "source"), [
    (".js", 'class Client { cache = new Cache(); } class Cache {}'),
    (".ts", 'class Client { cache = new Cache(); } class Cache {}'),
    (".java", 'class Client { Repo repo = new Repo(); } class Repo {}'),
    (".cs", 'class Client { Repo repo = new Repo(); } class Repo {}'),
    (".kt", 'class Client {\n val cache = Cache()\n}\nclass Cache {}\n'),
    (".swift", 'class Client { var cache = Cache() }\nclass Cache {}'),
])
def test_declared_field_initializers_create_instances(tmp_path: Path, suffix: str, source: str) -> None:
    assert any(r.kind == "create_instance" for r in _resolved(source, suffix))
    assert "new " in _document(tmp_path, source, {"enable": True}, suffix)


@pytest.mark.parametrize(("suffix", "source"), [
    (".kt", 'class Client(val repo: Repo) {}\nclass Repo {}\n'),
    (".ts", 'class Client { constructor(private repo: Repo) {} } class Repo {}'),
])
def test_constructor_property_parameters_are_retained(tmp_path: Path, suffix: str, source: str) -> None:
    assert any(r.kind == "references" for r in _resolved(source, suffix))
    assert "repo = repo" not in _document(tmp_path, source, {"enable": True}, suffix)


def test_importing_a_nonexported_javascript_class_does_not_resolve(tmp_path: Path) -> None:
    (tmp_path / "repo.js").write_text('class Repo {}', encoding="utf-8")
    (tmp_path / "client.js").write_text('import {Repo} from "./repo.js"; new Repo();', encoding="utf-8")
    settings = _config(tmp_path, {"enable": True})
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation)).generate([str(tmp_path)])
    assert "[Repo References]" not in output


def test_negated_construction_is_creation_not_association(tmp_path: Path) -> None:
    output = _document(tmp_path, 'class Repo {}\nclass Client { run() { this.flag = !new Repo(); } }', {"enable": True})
    relations = _resolved('class Repo {}\nclass Client { run() { this.flag = !new Repo(); } }')
    assert [r.kind for r in relations] == ["create_instance"]
    assert "new " in output


def test_nested_method_parameters_do_not_leak_into_outer_ruby_method(tmp_path: Path) -> None:
    source = 'class Client\n def run\n  def inner(repo)\n   repo.check\n  end\n  repo.check\n end\nend\n'
    output = _document(tmp_path, source, {"enable": True, "class": {"call_instance": True}}, ".rb")
    assert output.count("call repo.check") == 1
    assert not any(r.source == "Client.run" and r.kind.endswith("call_instance") for r in _resolved(source, ".rb"))


def test_all_disabled_categories_preserve_structure(tmp_path: Path) -> None:
    options = {"enable": True, "include_import": False, "class": {
        kind: False for kind in CLASS_RELATION_KINDS
    }}
    assert _document(tmp_path, _JS, options) == _document(tmp_path, _JS, {"enable": False})


def test_export_facts_show_names_without_initializer_bodies(tmp_path: Path) -> None:
    output = _document(tmp_path, 'export const settings = { token: "DO_NOT_COPY_INITIALIZER" };', {"enable": True})
    assert "export settings" in output
    assert "DO_NOT_COPY_INITIALIZER" not in output


def test_default_identifier_export_resolves_to_its_class(tmp_path: Path) -> None:
    (tmp_path / "repo.js").write_text('class Repo {}\nexport default Repo;', encoding="utf-8")
    (tmp_path / "client.js").write_text('import Storage from "./repo.js"; new Storage();', encoding="utf-8")
    settings = _config(tmp_path, {"enable": True})
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=settings.relation)).generate([str(tmp_path)])
    assert "[Repo References]\nclient.js" in output


def test_constructor_property_primitive_is_not_an_instance_dependency(tmp_path: Path) -> None:
    source = 'class Client { constructor(private count: number) {} }'
    assert not _resolved(source, ".ts")
    assert "count = count" not in _document(tmp_path, source, {"enable": True}, ".ts")


@pytest.mark.parametrize(("suffix", "source", "exported"), [
    (".java", 'module example { exports app.api; }', "exports app.api"),
    (".scala", 'export repo.save\n', "export repo.save"),
    (".rs", 'pub use app::Repo;', "pub use app::Repo"),
])
@pytest.mark.parametrize("enabled", [True, False])
def test_native_explicit_export_syntax(tmp_path: Path, suffix: str, source: str, exported: str, enabled: bool) -> None:
    output = _document(tmp_path, source, {"enable": enabled}, suffix)
    assert any(r.kind == "export" for r in _resolved(source, suffix))
    assert exported in output


@pytest.mark.parametrize(("suffix", "source"), [(".rb", "require module_name\n"), (".lua", "require(module_name)\n")])
def test_dynamic_require_argument_is_not_a_literal_file_target(tmp_path: Path, suffix: str, source: str) -> None:
    assert not any(r.kind == "import" for r in _resolved(source, suffix))
    assert "import " not in _document(tmp_path, source, {"enable": True}, suffix)


@pytest.mark.parametrize(("suffix", "source"), [
    (".c", "struct Repo { int value; }; void run(void) { Repo(); }"),
    (".ex", "defmodule Client do\n def run(repo), do: repo.check()\nend\n"),
    (".lua", "local Repo = {}; function run(repo) repo:check() end"),
    (".html", '<script>const source = "new Repo()";</script>'),
    (".css", '.example { content: "new Repo()"; }'),
])
def test_grammars_without_class_relations_do_not_invent_classes(tmp_path: Path, suffix: str, source: str) -> None:
    assert not _resolved(source, suffix)
    assert "### Relations" not in _document(tmp_path, source, {"enable": True}, suffix)


def test_relation_extraction_reuses_the_existing_parser_request(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    handler = next(h for h in create_default_handlers() if h.extension == "js")
    parser = handler.get_parser()
    requests: list[str] = []

    def requested_parser():
        """Record acquisition while returning the real parser unchanged."""
        requests.append("parser")
        return parser

    monkeypatch.setattr(handler, "get_parser", requested_parser)
    path = tmp_path / "source.js"
    path.write_text(_JS, encoding="utf-8")
    settings = _config(tmp_path, {"enable": True})
    generator = ContextGenerator([handler], style="simple", relation=settings.relation)
    assert "new Client" in generator.generate([str(path)])
    assert requests == ["parser"]


def test_computed_python_export_names_are_not_evaluated(tmp_path: Path) -> None:
    source = 'name = "Repo"\n__all__ = [f"{name}"]\n'
    assert "export " not in _document(tmp_path, source, {"enable": True}, ".py")


def test_python_export_literal_escapes_are_decoded(tmp_path: Path) -> None:
    source = 'class Repo: pass\n__all__ = ["R\\u0065po"]\n'
    assert "export class Repo:" in _document(tmp_path, source, {"enable": True}, ".py")


@pytest.mark.parametrize("relation", [{}, {"enable": False}, {"enable": True}])
@pytest.mark.parametrize(("source", "expected"), [
    ('export class Repo { save() {} }', 'export class Repo:'),
    ('export function save() {}', 'export save()'),
    ('export const settings = {secret: "hidden"};', 'export settings'),
    ('export {Repo} from "./repo.js";', 'export Repo'),
])
def test_exports_are_structure_independent_of_relation_options(
    tmp_path: Path, relation: dict, source: str, expected: str,
) -> None:
    output = _document(tmp_path, source, relation)
    assert output.count(expected) == 1
    assert "hidden" not in output
    path = tmp_path / "source.js"
    assert expected in create_generator(GeneratorConfig(enable_comment=False, style="simple")).generate([str(path)])
