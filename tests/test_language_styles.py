"""Language-style selection and source-independent signature layout."""

from html import unescape

import pytest

from test_output_formats import _cli, _config


# Requirement: style is independent of output format and parser.
@pytest.mark.parametrize("style", ["auto", "simple", "c", "cpp", "csharp", "css", "elixir", "go", "html", "java",
                                   "javascript", "kotlin", "lua", "php", "python", "ruby", "rust", "scala",
                                   "swift", "typescript", "tsx"])
def test_configuration_selects_language_style(tmp_path, style):
    config = _config(tmp_path, {"style": style, "format": "mermaid"})
    assert getattr(config, "style", None) == style
    assert config.format == "mermaid"
    assert config.file is None


# Requirement: unspecified CLI options preserve YAML style.
def test_cli_style_overrides_yaml(tmp_path):
    source = tmp_path / "source.py"
    source.write_text("class Repo:\n def save(self, value: int) -> str: pass\n", encoding="utf-8")
    config = tmp_path / "settings.yaml"
    config.write_text("style: javascript\n", encoding="utf-8")
    result = _cli(tmp_path, str(source), "--config", str(config), "--style", "python")
    assert result.returncode == 0, result.stderr
    assert "def save(self, value: int) -> str:" in result.stdout


# Requirement: unknown or non-string styles are rejected.
@pytest.mark.parametrize("style", [None, True, 1, [], {}, "Python", "unknown"])
def test_configuration_rejects_invalid_style(tmp_path, style):
    from tskel.configuration import ConfigurationError
    with pytest.raises(ConfigurationError, match="style"):
        _config(tmp_path, {"style": style})


# Requirement: styles use parsed parameter data, not rendered text.
@pytest.mark.parametrize(("extension", "source", "type_name"), [
    ("py", "def save(value: int = 3) -> str: pass", "int"),
    ("java", "class Repo { String save(int value) { return null; } }", "int"),
    ("kt", "class Repo { fun save(value: Int): String = \"\" }", "Int"),
    ("swift", "class Repo { func save(value: Int) -> String { return \"\" } }", "Int"),
])
def test_parameter_metadata_is_extracted_from_ast(extension, source, type_name):
    from tskel.language_handlers import create_default_handlers
    handler = next(handler for handler in create_default_handlers() if handler.extension == extension)
    raw = source.encode()
    pending = [handler.get_parser().parse(raw).root_node]
    while pending:
        node = pending.pop()
        if handler.is_function_node(node):
            parse_function = getattr(handler, "parse_function", None)
            assert parse_function is not None, "Language styles require structured signature parsing"
            member = parse_function(node, raw)
            parameter = member.parameter_declarations[0]
            assert parameter.name == "value"
            assert parameter.type_name == type_name
            assert parameter.default_value == ("3" if extension == "py" else "")
            return
        pending.extend(node.named_children)
    pytest.fail("Fixture contains no function")


# Requirement: one forced signature style works in every format.
@pytest.mark.parametrize("output_format", ["text", "plantuml", "mermaid"])
@pytest.mark.parametrize(("style", "signature"), [
    ("python", "save(value: int) -> str"),
    ("javascript", "save(value: int): str"),
    pytest.param("java", "str save(int value)", marks=pytest.mark.detailed),
    pytest.param("go", "save(value int) str", marks=pytest.mark.detailed),
    pytest.param("php", "save(int $value): str", marks=pytest.mark.detailed),
])
def test_forced_style_is_shared_across_formats(tmp_path, output_format, style, signature):
    source = tmp_path / "source.py"
    source.write_text("class Repo:\n def save(self, value: int) -> str: pass\n", encoding="utf-8")
    result = _cli(tmp_path, str(source), "--style", style, "--format", output_format)
    assert result.returncode == 0, result.stderr
    if output_format == "text":
        signature = signature.replace("save(", "save(self, ")
    assert signature in unescape(result.stdout)


# Requirement: native Python comments, decorators and constants.
def test_python_style_writes_native_declarations(tmp_path):
    source = tmp_path / "source.py"
    source.write_text('class Repo:\n """Stores values."""\n MAX: int = 3\n @staticmethod\n def save(value: int) -> str: pass\n', encoding="utf-8")
    result = _cli(tmp_path, str(source), "--style", "python")
    assert result.returncode == 0, result.stderr
    assert "# Stores values." in result.stdout
    assert "MAX: int" in result.stdout
    assert "const MAX" not in result.stdout
    assert "@staticmethod\n  def save(value: int) -> str:" in result.stdout
    assert "[public" not in result.stdout


# Requirement: each parser has a native style writer.
@pytest.mark.parametrize("selection", ["auto", "native"])
@pytest.mark.parametrize(("extension", "source", "expected"), [
    ("py", "def save(value: int) -> str: pass", "def save(value: int) -> str:"),
    ("js", "function save(value) {}", "function save(value)"),
    ("php", "<?php function save(int $value): string {}", "function save(int $value): string"),
    ("java", "class Repo { public String save(int value) { return null; } }", "public String save(int value)"),
    ("ts", "function save(value: number): string { return ''; }", "function save(value: number): string"),
    ("tsx", "function save(value: number): string { return ''; }", "function save(value: number): string"),
    ("c", "int save(int value) { return value; }", "int save(int value)"),
    ("cpp", "int save(int value) { return value; }", "int save(int value)"),
    ("cs", "class Repo { public string Save(int value) { return null; } }", "public string Save(int value)"),
    ("go", "package main\nfunc Save(value int) string { return \"\" }", "func Save(value int) string"),
    ("kt", "fun save(value: Int): String = \"\"", "fun save(value: Int): String"),
    ("rb", "def save(value)\n value\nend", "def save(value)"),
    ("rs", "struct Repo {}\nimpl Repo { pub fn save(&self, value: i32) -> i32 { value } }", "fn Repo.save(&self, value: i32) -> i32"),
    ("scala", "def save(value: Int): String = \"\"", "def save(value: Int): String"),
    ("swift", "func save(value: Int) -> String { return \"\" }", "func save(value: Int) -> String"),
    ("lua", "function save(value) return value end", "function save(value)"),
    ("ex", "defmodule Repo do\n def save(value), do: value\nend", "def save(value)"),
    ("html", "<div>Repo</div>", "(no definitions found)"),
    ("css", ".repo { color: red; }", "(no definitions found)"),
])
def test_each_language_writes_native_signatures(tmp_path, extension, source, expected, selection):
    from tskel import GeneratorConfig, create_generator
    from tskel.language_handlers import LANGUAGE_STYLES
    path = tmp_path / f"source.{extension}"
    path.write_text(source, encoding="utf-8")
    style = LANGUAGE_STYLES[extension] if selection == "native" else "auto"
    output = create_generator(GeneratorConfig(enable_comment=False, style=style)).generate([str(path)])
    assert expected in output


# Request: prioritize simple Rust outlines -> Test: complex prefixes use only the common modifiers.
@pytest.mark.parametrize(('prefix', 'expected'), [
    ('pub const unsafe', 'pub unsafe fn read() -> i32'),
    ('pub(crate) const unsafe', 'unsafe fn read() -> i32'),
    ('pub(in crate) unsafe extern "C"', 'unsafe fn read() -> i32'),
])
def test_rust_native_normalizes_function_prefix(tmp_path, prefix, expected):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / 'source.rs'
    path.write_text(f'{prefix} fn read() -> i32 {{ 1 }}', encoding='utf-8')
    output = create_generator(GeneratorConfig(enable_comment=False, style='auto')).generate([str(path)])
    assert expected in output.splitlines()


# Requirement: changing layout must not lose source return types.
def test_native_c_retains_pointer_return_type(tmp_path):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / "source.c"
    path.write_text("const char *find(int value) { return 0; }", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style="c")).generate([str(path)])
    assert "const char* find(int value)" in output


# Requirement: source defaults and complex bindings remain visible.
@pytest.mark.parametrize("style", ["python", "java", "typescript"])
def test_forced_style_preserves_default_expressions(tmp_path, style):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / "source.py"
    path.write_text('def save(value: str = "a,b", *, count: int = 3) -> str: pass', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style=style)).generate([str(path)])
    assert '"a,b"' in output and "count" in output and "3" in output
    assert "*" in output


# Requirement: auto selects native declarations by default.
def test_default_style_is_native_auto(tmp_path):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / "source.py"
    path.write_text("class Repo:\n def save(self, value: int) -> str: pass\n", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False)).generate([str(path)])
    assert "def save(self, value: int) -> str:" in output
    assert "[public]" not in output


# Requirement: explicit simple style uses language-neutral declarations.
def test_simple_style_writes_language_neutral_declarations(tmp_path):
    source = tmp_path / "source.py"
    source.write_text("class Repo:\n def save(self, value: int) -> str: pass\n", encoding="utf-8")
    result = _cli(tmp_path, str(source), "--style", "simple")
    assert result.returncode == 0, result.stderr
    assert "[public] save(self, value: int) -> str" in result.stdout
    assert "def save(" not in result.stdout


# Requirement: declaration syntax cannot break export placement.
@pytest.mark.parametrize("style", ["auto", "python", "simple"])
def test_exported_function_stays_on_its_declaration(tmp_path, style):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / "source.js"
    path.write_text("export function save(value) {}", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style=style)).generate([str(path)])
    expected = {"auto": "export function save(value)", "python": "export def save(value):",
                "simple": "export save(value)"}[style]
    assert expected in output
    assert output.count("export ") == 1


# Requirement: constructors retain the source language keyword.
def test_native_python_constructor_keeps_def(tmp_path):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / "source.py"
    path.write_text("class Repo:\n def __init__(self, value: int): pass", encoding="utf-8")
    assert "def __init__(self, value: int):" in create_generator(GeneratorConfig(enable_comment=False)).generate([str(path)])


# Requirement: native container names and inheritance syntax.
@pytest.mark.parametrize(("extension", "source", "expected"), [
    ("java", "interface Repo {}", "interface Repo"),
    ("java", "class Base {} class Repo extends Base {}", "class Repo extends Base"),
    ("ex", "defmodule Repo do\n def save(value), do: value\nend", "defmodule Repo"),
])
def test_auto_style_uses_native_container_headers(tmp_path, extension, source, expected):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / f"source.{extension}"
    path.write_text(source, encoding="utf-8")
    assert expected in create_generator(GeneratorConfig(enable_comment=False)).generate([str(path)])


# Requirement: auto is selected per parsed file, including segments.
@pytest.mark.parametrize("output_format", ["text", "plantuml", "mermaid"])
def test_auto_style_handles_mixed_languages(tmp_path, output_format):
    from tskel import GeneratorConfig, create_generator
    (tmp_path / "python").mkdir()
    (tmp_path / "java").mkdir()
    (tmp_path / "python/repo.py").write_text("class Repo:\n def save(self, value: int) -> str: pass", encoding="utf-8")
    (tmp_path / "java/repo.java").write_text("class Repo { public String save(int value) { return null; } }", encoding="utf-8")
    generator = create_generator(GeneratorConfig(enable_comment=False, format=output_format))
    result = generator.generate_with_report([str(tmp_path)], segment=1)
    documents = [partition.document for partition in result.partitions]
    assert len(documents) == 2
    combined = unescape("\n".join(documents))
    assert "String save(int value)" in combined
    assert ("def save(self, value: int) -> str:" if output_format == "text" else "save(value: int) -> str") in combined
    assert result.processed_file_count == 2


# Requirement: style selection does not change relation ownership.
@pytest.mark.parametrize("style", ["auto", "java", "simple"])
def test_styles_keep_relations_under_their_source_method(tmp_path, style):
    from tskel import GeneratorConfig, create_generator
    from tskel.relation.relation_models import RelationConfigure
    path = tmp_path / "source.py"
    path.write_text("class Cache: pass\nclass Client:\n def __init__(self, value: int):\n  self.cache = Cache()\n def run(self): pass", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, style=style, relation=RelationConfigure(enable=True))).generate([str(path)])
    constructor = output.index("__init__(")
    event = output.index("new Cache")
    following = output.index("run(")
    assert constructor < event < following


# Requirement: omitted CLI style must preserve configured style.
def test_cli_preserves_yaml_style(tmp_path):
    path = tmp_path / "source.py"
    path.write_text("def save(value: int) -> str: pass", encoding="utf-8")
    config = tmp_path / "settings.yaml"
    config.write_text("style: javascript\n", encoding="utf-8")
    result = _cli(tmp_path, str(path), "--config", str(config))
    assert result.returncode == 0, result.stderr
    assert "function save(value: int): str" in result.stdout
    assert "def save(" not in result.stdout


# Requirement: style never selects the parser.
def test_style_follows_selected_parser_in_auto_mode(tmp_path):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / "source.h"
    path.write_text("class Repo { public: int save(int value) { return value; } };", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, lang="cpp")).generate([str(path)])
    assert "int save(int value)" in output
    assert "def save" not in output


# Native output snapshots complement, rather than replace, the simple goldens.
@pytest.mark.parametrize(("output_format", "extension"), [("text", "txt"), ("plantuml", "puml"), ("mermaid", "mmd")])
def test_native_output_matches_reviewed_golden(output_format, extension):
    from test_output_formats import FIXTURES
    from tskel import GeneratorConfig, create_generator
    from tskel.relation.relation_models import CLASS_RELATION_KINDS, RelationConfigure
    output = create_generator(GeneratorConfig(format=output_format, enable_comment=True,
                              relation=RelationConfigure(enable=True, class_kinds=CLASS_RELATION_KINDS))).generate(
                                  [str(FIXTURES / "sources/demo.py")])
    assert output == (FIXTURES / f"golden/native_{output_format}.{extension}").read_text(encoding="utf-8")


# Requirement: the shared sample must demonstrate both languages.
def test_style_sample_runs_from_yaml():
    from test_output_formats import ROOT
    result = _cli(ROOT, "--config", "examples/styles/settings.yaml")
    assert result.returncode == 0, result.stderr
    assert "def label(value: int) -> str:" in result.stdout
    assert "public static String label(int value)" in result.stdout


# Requirement: native presentation retains visibility filtering.
@pytest.mark.parametrize("public_only", [False, True])
def test_auto_style_preserves_public_filtering(tmp_path, public_only):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / "source.py"
    path.write_text("class Repo:\n def save(self): pass\n def _hidden(self): pass", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, public_only=public_only)).generate([str(path)])
    assert "def save(self):" in output
    assert ("def _hidden(self):" in output) == (not public_only)


# Requirement: source declaration keywords must retain their meaning.
@pytest.mark.parametrize(("extension", "source", "expected"), [
    ("py", "async def save(value: int) -> str: pass", "async def save(value: int) -> str:"),
    ("ex", "defmodule Repo do\n defp save(value), do: value\nend", "defp save(value)"),
    ("ex", "defmodule Repo do\n defmacro save(value), do: value\nend", "defmacro save(value)"),
    ("rs", "pub fn save(value: i32) -> i32 { value }", "pub fn save(value: i32) -> i32"),
    ("rb", "class Repo\n def self.save(value)\n value\n end\nend", "def self.save(value)"),
])
def test_native_styles_keep_declaration_keywords(tmp_path, extension, source, expected):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / f"source.{extension}"
    path.write_text(source, encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False)).generate([str(path)])
    assert expected in output
    assert "@async" not in output


# Requirement: native inheritance syntax must not change event labels.
def test_native_class_events_keep_their_labels_with_inheritance(tmp_path):
    from tskel import GeneratorConfig, create_generator
    from tskel.relation.relation_models import RelationConfigure
    path = tmp_path / "source.js"
    path.write_text("class Cache {} class Base {} class Client extends Base { cache = new Cache(); }", encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, relation=RelationConfigure(enable=True))).generate([str(path)])
    assert "new Cache" in output
    assert "Client: new Cache" not in output


# Requirement: formatting must preserve values inside defaults.
@pytest.mark.parametrize("output_format", ["text", "plantuml", "mermaid"])
def test_native_styles_preserve_spaces_inside_default_strings(tmp_path, output_format):
    from tskel import GeneratorConfig, create_generator
    path = tmp_path / "source.py"
    path.write_text('class Repo:\n def save(self, value: str = "a  b") -> str: pass', encoding="utf-8")
    output = create_generator(GeneratorConfig(enable_comment=False, format=output_format)).generate([str(path)])
    assert "a  b" in output
