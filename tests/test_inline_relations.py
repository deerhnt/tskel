# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
"""Verify relations are rendered within their owning source declarations."""

from test_relations import _document
from tskel import GeneratorConfig, create_generator
from tskel.relation.relation_models import CLASS_RELATION_KINDS, RelationConfigure
import pytest


def test_relations_are_inside_the_actual_method(tmp_path):
    source = '''import {Repo} from "./repo.js";
class Cache {}
class MathUtil { static round(value) {} }
export class Client {
  constructor(repo) { this.repo = repo; this.cache = new Cache(); }
  setRepo(repo) { this.repo = repo; }
  run(validator) { validator.check(); MathUtil.round(1); }
}
new Repo();
'''
    output = _document(tmp_path, source, {"enable": True, "class": {"call_instance": True, "call_static": True}})
    assert "### Relations" not in output
    assert "unknown" not in output
    assert "declaration not resolved" not in output
    assert 'import {Repo} from "./repo.js";' in output
    assert "export class Client:" in output
    constructor = output.split(" constructor(repo)", 1)[1].split(" [public] setRepo", 1)[0]
    assert "  new Cache" in constructor
    setter = output.split(" [public] setRepo(repo)", 1)[1].split(" [public] run", 1)[0]
    assert "    this.repo = repo" not in setter
    assert "new Cache" not in setter
    assert " call MathUtil.round" in output
    assert " call validator.check" in output
    assert output.count("new Cache") == 1
    assert "\nnew Repo" in output


def test_python_constructor_keeps_its_relation_owner(tmp_path):
    output = _document(tmp_path, 'class Cache: pass\nclass Client:\n def __init__(self):\n  self.cache = Cache()\n',
                       {"enable": True}, ".py")
    assert "__init__(self)\n   new Cache" in output


def test_multiple_import_bindings_render_one_source_statement(tmp_path):
    output = _document(tmp_path, 'import {Repo, Cache} from "./repo.js";', {"enable": True})
    assert output.count('import {Repo, Cache} from "./repo.js";') == 1


def test_hidden_method_does_not_attach_to_another_method(tmp_path):
    source = tmp_path / "source.ts"
    source.write_text('class Repo {} class Client { private hidden() { new Repo(); } public run() {} }', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", public_only=True, relation=RelationConfigure(enable=True))).generate([str(source)])
    assert "class Client:\n Client.hidden: new Repo" in output
    assert "run()\n  new Repo" not in output


def test_incoming_relation_uses_the_target_ast_range(tmp_path):
    target = tmp_path / "repo.js"
    target.write_text('class Outer { static Inner = class Repo {}; }\nexport class Repo extends Base {}', encoding="utf-8")
    source = tmp_path / "client.js"
    source.write_text('import {Repo} from "./repo.js"; new Repo();', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=RelationConfigure(enable=True))).generate([str(source), str(target)])
    assert "export class Repo(Base):\n\n[Repo References]\nclient.js" in output


def test_storage_stays_hidden_without_status_labels(tmp_path):
    source = 'class Utility { static run() {} } class Client { run(repo) { this.repo = repo; repo.save(); Utility.run(); } }'
    output = _document(tmp_path, source, {"enable": True, "class": {"call_instance": True, "call_static": True}})
    assert "call Utility.run" in output
    assert "this.repo = repo" not in output
    assert "call repo.save" not in output
    assert "target class unknown" not in output


@pytest.mark.parametrize(("suffix", "source"), [
    (".js", 'class Client { constructor(repo) { this.repo = repo; } }'),
    (".ts", 'class Repo {} class Client { constructor(repo: Repo) { this.repo = repo; } }'),
])
def test_field_assignments_are_hidden(tmp_path, suffix, source):
    output = _document(tmp_path, source, {"enable": True}, suffix)
    assert "this.repo = repo" not in output
    assert "constructor(repo" in output


def test_incoming_references_are_grouped_after_class_members(tmp_path):
    target = tmp_path / "repo.js"
    target.write_text('export class Repo { save() {} }', encoding="utf-8")
    source = tmp_path / "client.ts"
    source.write_text('''import {Repo} from "./repo.js";
class Client {
  constructor(repo: Repo) { this.repo = repo; }
  setRepo(repo: Repo) { this.repo = repo; }
}
function handle(service: Repo) { service.save(); service.save(); }
new Repo(); new Repo();
''', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=RelationConfigure(enable=True, class_kinds=CLASS_RELATION_KINDS))).generate([str(source), str(target)])
    target_block = output.split("## repo.js", 1)[1]
    assert "[public] save()\n\n[Repo References]\nclient.ts: Client.constructor, Client.setRepo, handle" in target_block
    assert target_block.count("client.ts") == 1
    assert "this.repo = repo" not in output
    assert "<module>" not in target_block
    assert "new Repo" not in target_block
    assert "->" not in output
    source_block = output.split("## repo.js", 1)[0]
    assert source_block.splitlines().count("new Repo") == 2


def test_caller_grouping_never_includes_line_numbers(tmp_path):
    target = tmp_path / "repo.js"
    target.write_text('export class Repo { save() {} }', encoding="utf-8")
    source = tmp_path / "client.js"
    source.write_text('import {Repo} from "./repo.js";\nnew Repo();\nnew Repo();\nfunction run() { new Repo(); }\n', encoding="utf-8")
    generator = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=RelationConfigure(enable=True)))
    output = generator.generate([str(source), str(target)])
    assert "[public] save()\n\n[Repo References]\nclient.js: run" in output
    assert "new Repo\nnew Repo" in output
    assert "L1" not in output
    assert "L2" not in output
    assert "L3" not in output
    assert "L4" not in output


def test_reference_sections_stay_with_their_target_class(tmp_path):
    target = tmp_path / "repo.js"
    target.write_text('export class First { first() {} }\nexport class Second { second() {} }', encoding="utf-8")
    first = tmp_path / "first.js"
    first.write_text('import {First} from "./repo.js"; new First();', encoding="utf-8")
    second = tmp_path / "second.js"
    second.write_text('import {Second} from "./repo.js"; new Second();', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=RelationConfigure(enable=True))).generate([str(first), str(second), str(target)])
    target_block = output.split("## repo.js", 1)[1].split("## second.js", 1)[0]
    first_block, second_block = target_block.split("export class Second:", 1)
    assert "[public] first()\n\n[First References]\nfirst.js" in first_block
    assert "second.js" not in first_block
    assert "[public] second()\n\n[Second References]\nsecond.js" in second_block
    assert "first.js" not in second_block


def test_class_references_heading_and_spacing(tmp_path):
    target = tmp_path / "repo.js"
    target.write_text('export class Repo { save() {} }', encoding="utf-8")
    source = tmp_path / "client.js"
    source.write_text('import {Repo} from "./repo.js"; new Repo();', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=RelationConfigure(enable=True))).generate([str(source), str(target)])
    assert "export class Repo:\n [public] save()\n\n[Repo References]\nclient.js" in output
    assert "Used by:" not in output
    assert "\n  [Repo References]" not in output
    assert "\n client.js" not in output
    assert "\n  client.js" not in output
    assert "[Called]:" not in output


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize(("suffix", "parameter"), [(".js", "repo"), (".ts", "repo: Repo"), (".tsx", "repo: Repo")])
def test_constructor_and_method_signatures_have_one_leading_space(tmp_path, enabled, suffix, parameter):
    source = f"class Client {{ constructor({parameter}) {{ new Cache(); }} setRepo({parameter}) {{}} run() {{}} }}"
    output = _document(tmp_path, source, {"enable": enabled}, suffix)
    assert f" constructor({parameter})" in output.splitlines()
    assert f"  constructor({parameter})" not in output.splitlines()
    assert " [public] run()" in output.splitlines()
    assert f" [public] setRepo({parameter})" in output.splitlines()
    assert f"  [public] setRepo({parameter})" not in output.splitlines()
    if enabled:
        assert f" constructor({parameter})\n  new Cache" in output


@pytest.mark.parametrize("suffix", [".js", ".ts", ".tsx"])
def test_call_lines_have_exactly_one_leading_space(tmp_path, suffix):
    source = "class Client { run(validator) { validator.check(); } } function handle(service) { service.save(); }"
    output = _document(tmp_path, source, {"enable": True, "class": {"call_instance": True}}, suffix)
    assert " [public] run(validator)\n call validator.check" in output
    assert "handle(service)\n call service.save" in output
    assert "    call validator.check" not in output


@pytest.mark.parametrize("suffix", [".js", ".ts", ".tsx"])
def test_module_static_calls_have_one_leading_space(tmp_path, suffix):
    source = "class Utility { static run() {} } Utility.run();"
    output = _document(tmp_path, source, {"enable": True, "class": {"call_static": True}}, suffix)
    assert " call Utility.run" in output.splitlines()
    assert "call Utility.run" not in output.splitlines()
    assert "  call Utility.run" not in output.splitlines()


@pytest.mark.parametrize(("suffix", "source", "expected"), [
    (".js", "class Outer { static Inner = class Inner { run(validator) { validator.check(); } }; }",
     " Outer.run: call validator.check"),
    (".ts", "class Outer { static Inner = class Inner { run(validator) { validator.check(); } }; }",
     " Outer.run: call validator.check"),
    (".tsx", "class Outer { static Inner = class Inner { run(validator) { validator.check(); } }; }",
     " Outer.run: call validator.check"),
    (".py", "class Client:\n def run(self, validator):\n  validator.check()\n", " call validator.check"),
    (".py", "class Outer:\n class Inner:\n  def run(self, validator):\n   validator.check()\n",
     " call validator.check"),
])
def test_call_spacing_does_not_depend_on_nesting_or_language(tmp_path, suffix, source, expected):
    output = _document(tmp_path, source, {"enable": True, "class": {"call_instance": True}}, suffix)
    calls = [line for line in output.splitlines() if line.endswith("call validator.check")]
    assert calls == [expected]


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize(("suffix", "source", "last_member"), [
    (".js", "class First { run() {} } class Second {}", " [public] run()"),
    (".py", "class First:\n def run(self): pass\nclass Second: pass\n", "  [public] run(self)"),
])
def test_class_blocks_are_separated_by_two_blank_lines(tmp_path, enabled, suffix, source, last_member):
    output = _document(tmp_path, source, {"enable": enabled}, suffix)
    assert last_member + "\n\n\nclass Second:" in output
    assert last_member + "\n\n\n\nclass Second:" not in output


def test_empty_classes_are_separated_by_two_blank_lines(tmp_path):
    output = _document(tmp_path, "class First {} class Second {}", {"enable": True})
    assert "class First:\n\n\nclass Second:" in output


def test_class_reference_block_has_two_blank_lines_before_next_file(tmp_path):
    target = tmp_path / "a_repo.js"
    target.write_text("export class Repo { save() {} }", encoding="utf-8")
    caller = tmp_path / "z_client.js"
    caller.write_text('import {Repo} from "./a_repo.js"; new Repo();', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style="simple", relation=RelationConfigure(enable=True))).generate([str(target), str(caller)])
    assert "[Repo References]\nz_client.js\n\n\n## z_client.js" in output
    assert "z_client.js\n\n\n\n## z_client.js" not in output
