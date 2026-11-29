"""GOAL1: selectable class diagrams and unchanged text output.

Run: python -m pytest tests/test_output_formats.py -q -m "detailed or not detailed"
Select: python -m pytest tests/test_output_formats.py -q -k configuration
"""

from pathlib import Path
import os
import subprocess
import sys

import pytest
import yaml

from tskel import GeneratorConfig, create_generator
from tskel.configuration import CliOverrides, ConfigurationError, ConfigurationLoader
from tskel.relation.relation_models import CLASS_RELATION_KINDS, RelationConfigure

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "output_formats"


# Request: default to display and merge file output into --file [FILE].
@pytest.mark.parametrize(('format_name', 'extension', 'start'), [
    ('text', 'txt', '## source.py'),
    pytest.param('plantuml', 'puml', '@startuml', marks=pytest.mark.detailed),
    pytest.param('mermaid', 'mmd', 'classDiagram', marks=pytest.mark.detailed),
    pytest.param('json', 'json', '{', marks=pytest.mark.detailed),
])
@pytest.mark.parametrize('mode', ['display', 'default_file', 'named_file'])
def test_file_selects_output_destination(tmp_path, format_name, extension, start, mode):
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    arguments = [] if mode == 'display' else ['--file']
    if mode == 'named_file':
        arguments.append('chosen.custom')
    result = _cli(tmp_path, str(source), '--format', format_name, *arguments)
    assert result.returncode == 0, result.stderr
    assert result.stderr.startswith('Completed generating the code outline.\n\nFormat: ')
    if mode == 'display':
        assert 'Style: auto\nSource files: 1 files / 0.02 KB\nSource path:' in result.stderr
        assert result.stderr.endswith('Source path: source.py\n\n')
        assert result.stdout.startswith(start + '\n')
        assert 'Completed generating the code outline.' not in result.stdout
        assert 'Output file:' not in result.stdout
        assert 'Output directory:' not in result.stdout
        assert 'Output files:' not in result.stdout
        assert list(tmp_path.iterdir()) == [source]
    else:
        target = tmp_path / ('chosen.custom' if mode == 'named_file' else f'.tskel.{extension}')
        assert target.read_text(encoding='utf-8').startswith(start + '\n')
        assert '\n---\n' not in result.stdout
        assert 'Output files: 1 file' in result.stdout


# Request: --file 1 and --file true select the format default instead of a literal filename.
@pytest.mark.parametrize(('format_name', 'extension', 'start'), [
    ('text', 'txt', '## source.py'), ('plantuml', 'puml', '@startuml'), ('mermaid', 'mmd', 'classDiagram'), ('json', 'json', '{'),
])
@pytest.mark.parametrize(('equals', 'value'), [
    pytest.param(False, '1', id='False-1'),
    pytest.param(False, 'true', id='False-true', marks=pytest.mark.detailed),
    pytest.param(True, '1', id='True-1'),
    pytest.param(True, 'true', id='True-true', marks=pytest.mark.detailed),
])
def test_cli_file_enabled_values_select_default_filename(tmp_path, format_name, extension, start, value, equals):
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    settings = tmp_path / 'settings.yaml'
    settings.write_text('file: configured.custom\nformat: text\n', encoding='utf-8')
    arguments = [f'--file={value}'] if equals else ['--file', value]
    result = _cli(tmp_path, str(source), '--config', str(settings), '--format', format_name, *arguments)
    assert result.returncode == 0, result.stderr
    assert result.stderr.startswith('Completed generating the code outline.\n\nFormat: ')
    assert f'Format: {format_name}\nStyle: auto\nSource files: 1 files / 0.02 KB\nSource path:' in result.stderr
    assert (tmp_path / f'.tskel.{extension}').read_text(encoding='utf-8').startswith(start + '\n')
    assert not (tmp_path / value).exists()
    assert not (tmp_path / 'configured.custom').exists()
    assert 'Output files: 1 file' in result.stdout


def _cli(cwd: Path, *arguments: str):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    return subprocess.run([sys.executable, "-m", "tskel.cli", *arguments], cwd=cwd,
                          env=env, capture_output=True, text=True, encoding="utf-8")


def _config(tmp_path: Path, settings: dict, **overrides):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(settings), encoding="utf-8")
    return ConfigurationLoader().load(CliOverrides(config=str(path), **overrides), cwd=str(tmp_path))


# Request: unify YAML output selection under file -> Test: normalize once at the configuration boundary.
@pytest.mark.parametrize('format_name', ['text', 'plantuml', 'mermaid', 'json'])
@pytest.mark.parametrize(('value', 'expected'), [(False, None), ('chosen.custom', 'chosen.custom')])
def test_yaml_file_selects_output_destination(tmp_path, format_name, value, expected):
    config = _config(tmp_path, {'format': format_name, 'file': value})
    assert config.file == expected


# Request: CLI overrides YAML -> Test: bare --file resets a YAML path and uses the final format.
@pytest.mark.parametrize('yaml_file', [False, True, 'configured.custom'])
@pytest.mark.parametrize('cli_file', ['', 'selected.custom'])
@pytest.mark.parametrize(('format_name', 'extension'), [('text', 'txt'), ('plantuml', 'puml'), ('mermaid', 'mmd'), ('json', 'json')])
def test_cli_file_overrides_yaml_destination(tmp_path, yaml_file, cli_file, format_name, extension):
    config = _config(tmp_path, {'format': 'text', 'file': yaml_file}, file=cli_file, format=format_name)
    assert config.file == (cli_file or f'.tskel.{extension}')


@pytest.mark.parametrize('value', [None, '', 0, 1, 2.5, [], {}])
def test_yaml_file_rejects_invalid_destination(tmp_path, value):
    with pytest.raises(ConfigurationError, match="'file' must be a boolean or a non-empty filename"):
        _config(tmp_path, {'file': value})


def test_cli_rejects_unknown_option_before_writing(tmp_path):
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    result = _cli(tmp_path, str(source), '--file', '--unknown-option')
    assert result.returncode == 2
    assert result.stdout == ''
    assert 'unrecognized arguments: --unknown-option' in result.stderr
    assert list(tmp_path.iterdir()) == [source]


@pytest.mark.parametrize("relations", [False, True])
def test_simple_text_matches_golden(relations):
    relation = RelationConfigure(enable=True, class_kinds=CLASS_RELATION_KINDS) if relations else None
    output = create_generator(GeneratorConfig(enable_comment=True, relation=relation, style="simple")).generate([str(FIXTURES / "sources/demo.py")])
    name = "text_relations" if relations else "text"
    assert output == (FIXTURES / f"golden/{name}.txt").read_text(encoding="utf-8")


# Request: implement GOAL1 -> format selects the document syntax and default filename.
@pytest.mark.parametrize(("format_name", "extension"), [("text", "txt"), ("plantuml", "puml"), ("mermaid", "mmd"), ("json", "json")])
def test_configuration_selects_format(tmp_path, format_name, extension):
    config = _config(tmp_path, {"format": format_name, "file": True})
    assert config.format == format_name
    assert config.file == f".tskel.{extension}"


@pytest.mark.parametrize("value", [None, True, 1, "svg", "Mermaid", {}])
def test_configuration_rejects_unknown_format(tmp_path, value):
    with pytest.raises(ConfigurationError, match="format"):
        _config(tmp_path, {"format": value})


# Request: rename the original layout style to simple.
def test_simple_style_selects_original_layout(tmp_path):
    config = _config(tmp_path, {"style": "simple"})
    assert config.style == "simple"
    source = tmp_path / "source.py"
    source.write_text("class Repo:\n def save(self): pass\n", encoding="utf-8")
    result = _cli(tmp_path, str(source), "--style", "simple")
    assert result.returncode == 0, result.stderr
    assert "[public] save(self)" in result.stdout


# Request: check language support -> Test: unregistered languages never activate a suffix parser.
@pytest.mark.parametrize('output_format', ['text', 'plantuml', 'mermaid'])
@pytest.mark.parametrize('segment', [0, 1])
def test_unregistered_language_does_not_fall_back_to_suffix(tmp_path, output_format, segment):
    source = tmp_path / 'source.py'
    source.write_text('class ShouldNotBeParsed: pass\n', encoding='utf-8')
    result = create_generator(GeneratorConfig(enable_comment=False, lang='unsupported', format=output_format)).generate_with_report(
        [str(source)], segment=segment)
    assert result.processed_file_count == 0
    assert result.class_names == []
    assert result.total_size_bytes == 0
    assert not result.partitions
    assert 'ShouldNotBeParsed' not in result.document


# Request: include the selected format/style and a bottom blank line in summaries.
@pytest.mark.parametrize("format_name", [
    "text",
    pytest.param("plantuml", marks=pytest.mark.detailed),
    pytest.param("mermaid", marks=pytest.mark.detailed),
])
@pytest.mark.parametrize("mode", ["print", "file", "segment"])
def test_cli_summary_shows_selected_settings_with_bottom_blank_line(tmp_path, format_name, mode):
    source = tmp_path / "source.py"
    source.write_text("class Repo: pass\n", encoding="utf-8")
    arguments = [] if mode == "print" else ["--file"]
    if mode == "segment":
        arguments.append("--segment=1")
    result = _cli(tmp_path, str(source), "--format", format_name, "--style", "python", *arguments)
    assert result.returncode == 0, result.stderr
    status = result.stderr
    assert status.startswith("Completed generating the code outline.\n\nFormat: ")
    assert f"Format: {format_name}\nStyle: python\n" in status
    assert "Source files: 1 files / 0.02 KB\nSource path:" in status
    assert f"Style: python\nSource files: 1 files / 0.02 KB\nSource path: source.py\n\n" in status


# Request: summary settings include the effective defaults.
def test_cli_summary_shows_default_settings(tmp_path):
    source = tmp_path / "source.py"
    source.write_text("class Repo: pass\n", encoding="utf-8")
    result = _cli(tmp_path, str(source))
    assert result.returncode == 0, result.stderr
    assert "Format: text\nStyle: auto\n" in result.stderr


# Request: add a blank line between classes in Mermaid and PlantUML source.
@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_diagrams_separate_class_blocks_with_blank_line(tmp_path, format_name):
    source = tmp_path / "source.py"
    source.write_text("class First: pass\nclass Second: pass\n", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate([str(source)])
    lines = output.splitlines()
    class_lines = [index for index, line in enumerate(lines) if line.startswith("  class ")]
    assert len(class_lines) == 2
    assert lines[class_lines[1] - 1] == ""


# Request: add a blank line between diagram package/namespace blocks.
@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_diagrams_separate_package_blocks_with_blank_line(tmp_path, format_name):
    for name in ["first.py", "second.py"]:
        (tmp_path / name).write_text("class Repo: pass\n", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate([str(tmp_path)])
    lines = output.splitlines()
    package_lines = [index for index, line in enumerate(lines)
                     if line.startswith(("package ", "namespace "))]
    assert len(package_lines) == 2
    assert lines[package_lines[1] - 2:package_lines[1]] == ["}", ""]


def test_explicit_format_overrides_yaml(tmp_path):
    config = _config(tmp_path, {"format": "mermaid", "file": True}, format="plantuml")
    assert config.format == "plantuml"
    assert config.file == ".tskel.puml"
    explicit = _config(tmp_path, {"format": "mermaid", "file": "chosen.custom"}, format="plantuml")
    assert explicit.file == "chosen.custom"


# Request: implement GOAL1 -> CLI generates diagram source, not text headers.
@pytest.mark.detailed
@pytest.mark.parametrize(("format_name", "start", "extension"), [("plantuml", "@startuml", "puml"), ("mermaid", "classDiagram", "mmd")])
def test_cli_selects_diagram(tmp_path, format_name, start, extension):
    source = tmp_path / "source.py"
    source.write_text("class Repo:\n def save(self, value: int) -> None: pass\n", encoding="utf-8")
    printed = _cli(tmp_path, str(source), "--format", format_name)
    assert printed.returncode == 0, printed.stderr
    summary, diagram = printed.stderr, printed.stdout
    assert diagram.startswith(start + "\n")
    assert "Repo" in printed.stdout and "save(value: int)" in printed.stdout
    assert "self" not in printed.stdout and "Base path" not in printed.stdout
    assert summary.startswith("Completed generating the code outline.\n\nFormat: ")
    assert not (tmp_path / f".tskel.{extension}").exists()
    written = _cli(tmp_path, str(source), "--file", "--format", format_name)
    assert written.returncode == 0, written.stderr
    saved = (tmp_path / f".tskel.{extension}").read_text(encoding="utf-8")
    assert saved.rstrip('\r\n') + '\n\n' == diagram


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_diagrams_use_structured_members(tmp_path, format_name):
    config = _config(tmp_path, {"format": format_name, "relation": {"enable": True, "class": {"call_instance": True, "call_static": True}}})
    output = create_generator(GeneratorConfig(format=config.format, enable_comment=True, relation=config.relation)).generate([str(FIXTURES / "sources/demo.py")])
    assert "Client" in output and "Base" in output and "Repo" in output
    assert "<|--" in output
    for kind in CLASS_RELATION_KINDS:
        assert kind in output
    assert "handle(" not in output and "self" not in output
    assert "Stores records." in output and "Client documentation." in output
    assert "MAX_RETRIES" in output and "repository" in output
    assert "ABC" not in output
    assert output.count("..>") == 4
    assert "[Repo References]" not in output


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_duplicate_class_labels_have_distinct_nodes(tmp_path, format_name):
    for name in ["a-b.py", "a_b.py"]:
        (tmp_path / name).write_text("class Repo: pass\n", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate([str(tmp_path)])
    assert output.count('"Repo"') == 2
    assert output == create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate([str(tmp_path)])


@pytest.mark.parametrize(("format_name", "extension"), [("plantuml", "puml"), ("mermaid", "mmd")])
def test_segments_are_standalone_diagrams(tmp_path, format_name, extension):
    (tmp_path / "nested").mkdir()
    (tmp_path / "repo.js").write_text("export class Repo {}", encoding="utf-8")
    (tmp_path / "nested/client.js").write_text('import {Repo} from "../repo.js"; export class Client { run() { new Repo(); } }', encoding="utf-8")
    generator = create_generator(GeneratorConfig(enable_comment=False, format=format_name, relation=RelationConfigure(enable=True)))
    result = generator.generate_with_report([str(tmp_path)], segment=1)
    assert {p.relative_path for p in result.partitions} == {f"_root.{extension}", f"nested.{extension}"}
    assert "..>" in result.document
    assert "### Directory Index" not in result.document
    assert f"_root.{extension}" in result.document
    for partition in result.partitions:
        assert "..>" not in partition.document
        if format_name == "plantuml":
            assert partition.document.count("@startuml") == 1
            assert partition.document.count("@enduml") == 1
        else:
            assert partition.document.count("classDiagram") == 1


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_empty_diagram_is_valid_source(tmp_path, format_name):
    source = tmp_path / "source.py"
    source.write_text("def handle(): pass\n", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate([str(source)])
    assert "No classes found" in output
    assert "handle(" not in output


# Request: GOAL1 diagrams retain members using every supported grammar binding.
GRAMMAR_CASES = [
    ("py", "class Repo:\n def save(self, value: int) -> str: pass\n", "class", "save", "value: int", "str"),
    ("js", "class Repo { save(value) {} }", "class", "save", "value", ""),
    ("php", '<?php class Repo { public function save(int $value): string {} }', "class", "save", "int $value", "string"),
    ("java", 'class Repo { public String save(int value) { return ""; } }', "class", "save", "int value", "String"),
    ("ts", 'class Repo { save(value: number): string { return ""; } }', "class", "save", "value: number", "string"),
    ("tsx", 'class Repo { save(value: number): string { return ""; } }', "class", "save", "value: number", "string"),
    ("c", "struct Repo { int value; };", "struct", "", "", ""),
    ("cpp", "class Repo { public: int save(int value) { return value; } };", "class", "save", "int value", "int"),
    ("cs", 'class Repo { public string Save(int value) { return ""; } }', "class", "Save", "int value", "string"),
    ("go", 'package main\ntype Repo struct {}\nfunc (r Repo) Save(value int) string { return "" }', "struct", "Save", "value int", "string"),
    ("kt", 'class Repo {\n fun save(value: Int): String { return "" }\n}', "class", "save", "value: Int", "String"),
    ("rb", "class Repo\n def save(value)\n value\n end\nend", "class", "save", "value", ""),
    ("rs", "struct Repo {}\nimpl Repo { pub fn save(&self, value: i32) -> i32 { value } }", "struct", "save", "value: i32", "i32"),
    ("scala", 'class Repo { def save(value: Int): String = "" }', "class", "save", "value: Int", "String"),
    ("swift", 'class Repo { func save(value: Int) -> String { return "" } }', "class", "save", "value: Int", "String"),
    ("html", "<div>Repo</div>", "", "", "", ""),
    ("css", ".repo { color: red; }", "", "", "", ""),
    ("lua", "function save(value) return value end", "", "", "", ""),
    ("ex", "defmodule Repo do\n def save(value), do: value\nend", "", "", "", ""),
]


@pytest.mark.parametrize(("extension", "source", "kind", "method", "parameter", "return_type"), GRAMMAR_CASES)
def test_structured_extraction_covers_supported_grammars(extension, source, kind, method, parameter, return_type):
    from tskel.language_handlers import create_default_handlers
    from tskel.structure_extractor import StructureExtractor
    handler = next(handler for handler in create_default_handlers() if handler.extension == extension)
    raw = source.encode()
    root = handler.get_parser().parse(raw).root_node
    assert not root.has_error
    structure = StructureExtractor(handler, set()).extract(root, raw)
    if not kind:
        assert not structure.classes
        return
    assert structure.classes[0].kind == kind
    if method:
        member = next(item for item in structure.classes[0].members if item.name == method)
        assert member.parameters == (parameter,)
        assert member.type_name == return_type


@pytest.mark.parametrize(("extension", "source", "name", "type_name"), [
    ("java", "class Repo { private int count; }", "count", "int"),
    ("ts", "class Repo { private count: number; }", "count", "number"),
    ("go", "package main\ntype Repo struct { Count int }", "Count", "int"),
    ("rs", "struct Repo { count: i32 }", "count", "i32"),
    ("kt", "class Repo {\n private val count: Int = 1\n}", "count", "Int"),
    ("swift", "class Repo { var count: Int = 1 }", "count", "Int"),
    ("py", "class Repo:\n count: int = 1\n", "count", "int"),
])
def test_instance_attributes_are_structured(extension, source, name, type_name):
    from tskel.language_handlers import create_default_handlers
    from tskel.structure_extractor import StructureExtractor
    handler = next(handler for handler in create_default_handlers() if handler.extension == extension)
    raw = source.encode()
    structure = StructureExtractor(handler, set()).extract(handler.get_parser().parse(raw).root_node, raw)
    assert name in {item.name for item in structure.classes[0].members}
    member = next(item for item in structure.classes[0].members if item.name == name)
    assert member.is_attribute
    assert member.type_name == type_name
    assert "static" not in member.modifiers


def test_plantuml_member_notes_use_unambiguous_block_syntax():
    output = create_generator(GeneratorConfig(format="plantuml", enable_comment=True)).generate([str(FIXTURES / "sources/demo.py")])
    assert "::repository\n" in output
    assert "::run\n" in output
    assert "end note" in output


def test_mermaid_omits_member_notes():
    output = create_generator(GeneratorConfig(format="mermaid", enable_comment=True)).generate([str(FIXTURES / "sources/demo.py")])
    assert "Stores records." in output
    assert "Saves one record." not in output
    assert "Property documentation." not in output


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
@pytest.mark.parametrize(("suffix", "source"), [
    (".py", "class Base: pass\nclass Child(Base): pass\n"),
    (".java", "class Base {} class Child extends Base {}"),
    (".cpp", "class Base {}; class Child : public Base {};"),
    (".cs", "class Base {} class Child : Base {}"),
    (".swift", "class Base {}\nclass Child: Base {}"),
])
def test_inheritance_does_not_require_relation_output(tmp_path, format_name, suffix, source):
    path = tmp_path / ("source" + suffix)
    path.write_text(source, encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate([str(path)])
    assert output.count("<|--") == 1
    assert "..>" not in output


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_cross_file_inheritance_uses_import_alias(tmp_path, format_name):
    (tmp_path / "base.js").write_text("export class Base {}", encoding="utf-8")
    (tmp_path / "child.js").write_text('import {Base as Parent} from "./base.js"; export class Child extends Parent {}', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate([str(tmp_path)])
    assert output.count("<|--") == 1
    assert '"Parent"' not in output


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_unknown_targets_and_module_events_do_not_create_nodes(tmp_path, format_name):
    path = tmp_path / "source.ts"
    path.write_text('class Repo {} class Client extends External { run(service: Unknown) { service.save(); new Repo(); } } function handle(service: Repo) { service.save(); }', encoding="utf-8")
    settings = RelationConfigure(enable=True, class_kinds=CLASS_RELATION_KINDS)
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name, relation=settings)).generate([str(path)])
    assert "External" not in output and '"Unknown"' not in output
    assert output.count("..>") == 1
    assert "create_instance" in output


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_relation_options_filter_and_aggregate_graph_edges(tmp_path, format_name):
    path = tmp_path / "source.ts"
    path.write_text('class Repo { static ping() {} } class Client { run(repo: Repo) { repo.save(); repo.save(); new Repo(); Repo.ping(); } }', encoding="utf-8")
    relation = RelationConfigure(enable=True, class_kinds=frozenset({"call_instance"}))
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name, relation=relation)).generate([str(path)])
    assert output.count("..>") == 1
    assert "call_instance" in output
    assert "create_instance" not in output and "call_static" not in output


def test_diagram_extraction_does_not_render_simple_structure():
    from tskel.file_processor import FileProcessor
    from tskel.language_handlers import PythonHandler
    result = FileProcessor(PythonHandler(), extract_structure=True).process(str(FIXTURES / "sources/demo.py"))
    assert result.structure.classes
    assert result.structure_lines == []
    text = FileProcessor(PythonHandler()).process(str(FIXTURES / "sources/demo.py"))
    assert result.class_names == text.class_names
    assert result.size_bytes == text.size_bytes


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_public_only_and_comment_scope_apply_to_diagrams(tmp_path, format_name):
    source = tmp_path / "source.py"
    source.write_text('class Client:\n """Class docs."""\n def save(self):\n  """Method docs."""\n  pass\n def _hidden(self): pass\n', encoding="utf-8")
    from tskel.comment_types import CommentType
    output = create_generator(GeneratorConfig(format=format_name, public_only=True, enable_comment=True,
                              comment_scope={CommentType.CLASS})).generate([str(source)])
    assert "Class docs." in output
    assert "Method docs." not in output and "_hidden(" not in output


def test_multiple_fields_do_not_include_initializer_bindings():
    from tskel.language_handlers import JavaHandler
    from tskel.structure_extractor import StructureExtractor
    handler = JavaHandler()
    raw = b"class Repo { int first = initialize(1), second = 2; }"
    model = StructureExtractor(handler, set()).extract(handler.get_parser().parse(raw).root_node, raw)
    assert [member.name for member in model.classes[0].members] == ["first", "second"]


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_escaping_preserves_one_diagram_and_drops_receiver(format_name):
    output = create_generator(GeneratorConfig(format=format_name, enable_comment=True)).generate([str(FIXTURES / "sources/escaping.py")])
    assert "self" not in output
    if format_name == "mermaid":
        assert "dict~str/ int~" in output
        assert "&quot;text&quot;" in output
    else:
        assert output.splitlines().count("@startuml") == 1
        assert output.splitlines().count("@enduml") == 1
        assert "end&#32;note" in output


def test_java_package_visibility_is_preserved():
    from tskel.language_handlers import JavaHandler
    from tskel.structure_extractor import StructureExtractor
    handler = JavaHandler()
    raw = b"class Repo { int count; void save() {} }"
    model = StructureExtractor(handler, set()).extract(handler.get_parser().parse(raw).root_node, raw)
    assert {member.visibility for member in model.classes[0].members} == {"package"}


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_all_declared_java_bases_are_linked(tmp_path, format_name):
    path = tmp_path / "source.java"
    path.write_text("class Base {} interface First {} interface Second {} class Child extends Base implements First, Second {}", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate([str(path)])
    assert output.count("<|--") == 3


@pytest.mark.parametrize(("suffix", "source"), [(".java", "enum Mode { ON, OFF }"), (".cpp", "enum Mode { ON, OFF };")])
def test_enums_retain_their_values(tmp_path, suffix, source):
    path = tmp_path / ("source" + suffix)
    path.write_text(source, encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format="mermaid")).generate([str(path)])
    assert "<<Enumeration>>" in output
    assert "+ON" in output and "+OFF" in output


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_segment_root_name_collision_is_rejected(tmp_path, format_name):
    (tmp_path / "_root").mkdir()
    (tmp_path / "_root/source.py").write_text("class Repo: pass\n", encoding="utf-8")
    with pytest.raises(ValueError, match="reserved"):
        create_generator(GeneratorConfig(enable_comment=False, format=format_name)).generate_with_report([str(tmp_path)], segment=1)


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize(("source", "edges"), [
    ("class Base: pass\nBase = object()\nclass Child(Base): pass\n", 0),
    ("class Base: pass\nclass Child(Base):\n Base = object()\n", 1),
])
def test_inheritance_uses_the_enclosing_binding_scope(tmp_path, format_name, enabled, source, edges):
    path = tmp_path / "source.py"
    path.write_text(source, encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name, relation=RelationConfigure(enable=enabled))).generate([str(path)])
    assert output.count("<|--") == edges


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_public_only_keeps_abstract_class_metadata(tmp_path, format_name):
    source = tmp_path / "source.py"
    source.write_text("from abc import abstractmethod\nclass Base:\n @abstractmethod\n def _hidden(self): pass\n", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=format_name, public_only=True)).generate([str(source)])
    assert "_hidden" not in output
    assert "abstract class" in output if format_name == "plantuml" else "<<Abstract>>" in output


def test_non_receiver_parameters_named_self_are_retained(tmp_path):
    source = tmp_path / "source.js"
    source.write_text("class Repo { save(self, cls) {} }", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format="plantuml")).generate([str(source)])
    assert "save(self, cls)" in output


def test_mermaid_function_attributes_remain_attributes():
    output = create_generator(GeneratorConfig(enable_comment=False, format="mermaid")).generate([str(FIXTURES / "sources/callbacks.ts")])
    assert "callback: &#40;value: number&#41; =&gt; string" in output
    assert "values: Map~string/ number~" in output


@pytest.mark.parametrize(("format_name", "extension"), [("plantuml", "puml"), ("mermaid", "mmd")])
def test_simple_diagrams_match_golden(format_name, extension):
    generator = create_generator(GeneratorConfig(format=format_name, enable_comment=True, style="simple",
                                 relation=RelationConfigure(enable=True, class_kinds=CLASS_RELATION_KINDS)))
    output = generator.generate([str(FIXTURES / "sources/demo.py")])
    assert output == (FIXTURES / f"golden/{format_name}.{extension}").read_text(encoding="utf-8")


@pytest.mark.parametrize("format_name", ["plantuml", "mermaid"])
def test_diagram_generation_reuses_one_parser_request(tmp_path, monkeypatch, format_name):
    from tskel import ContextGenerator
    from tskel.language_handlers import PythonHandler
    handler = PythonHandler()
    parser = handler.get_parser()
    requests = []
    def requested_parser():
        requests.append("parser")
        return parser
    monkeypatch.setattr(handler, "get_parser", requested_parser)
    source = tmp_path / "source.py"
    source.write_text("class Repo: pass\n", encoding="utf-8")
    output = ContextGenerator([handler], output_format=format_name).generate([str(source)])
    assert "Repo" in output
    assert requests == ["parser"]


def test_cli_keeps_yaml_format_when_option_is_omitted(tmp_path):
    source = tmp_path / "source.py"
    source.write_text("class Repo: pass\n", encoding="utf-8")
    path = tmp_path / "settings.yaml"
    path.write_text("format: mermaid\n", encoding="utf-8")
    result = _cli(tmp_path, str(source), "--config", str(path))
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("classDiagram\n")


def test_python_attribute_visibility_uses_declared_names():
    from tskel.language_handlers import PythonHandler
    from tskel.structure_extractor import StructureExtractor
    handler = PythonHandler()
    raw = b"class Repo:\n _count: int = 1\n __secret: str = ''\n"
    model = StructureExtractor(handler, set()).extract(handler.get_parser().parse(raw).root_node, raw)
    assert {member.name: member.visibility for member in model.classes[0].members} == {"_count": "protected", "__secret": "private"}
