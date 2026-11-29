"""Verify reviewed structural outlines against real fixtures for every handler."""

from pathlib import Path

import pytest

from tskel.ast_walker import AstWalker
from tskel import GeneratorConfig, create_generator
from tskel.language_handlers import create_default_handlers


CODE = Path(__file__).parent / "testdata" / "code"
EXPECTED = {
    "py": ['class Base:', 'class Sample(Base):', 'LIMIT: int', 'def __init__(self):',
           'def read(self, value: int = 2, *, strict: bool = True) -> str:',
           '@staticmethod', 'def build(value: str) -> str:'],
    "js": ['class Sample extends Base', 'static LIMIT', 'constructor(value)',
           'read(value: number): string', 'async load(value = "a  b")', '#hidden()',
           'function greet(name = "guest")'],
    "php": ['class Sample extends Base', 'const LIMIT', 'public function __construct(int $value)',
            'public function read(?string $value = null): ?string',
            'protected static function hidden(int $value = 2): void',
            'function greet(string $name = "guest"): string'],
    "java": ['interface Reader', 'public String read(int value)',
             'class Sample extends Base implements Reader', 'static final int LIMIT',
             'public Sample(int value)', 'public final String read(int value)',
             'protected static void hidden(String... values)'],
    "ts": ['class Sample extends Base', 'static readonly LIMIT: number',
           'public constructor(private value: number)', 'public read(value?: number): string',
           'protected hidden(value: number = 2): void',
           'function greet(name: string = "guest"): string'],
    "tsx": ['class Sample extends Base', 'static readonly LIMIT: number',
            'public constructor(private value: number)', 'public read(value?: number): string',
            'protected hidden(value: number = 2): void',
            'function greet(name: string = "guest"): string', 'function View()'],
    "html": [],
    "css": [],
    "c": ['struct Sample', 'union Value', 'enum Mode', 'const char* read(int value)', 'static int count(void)'],
    "cpp": ['class Sample : Base', 'static const int LIMIT', 'public Sample(int value)',
            'public virtual const char* read(int value) const', 'public static int count(int value)',
            'protected void hidden(int value = 2)',
            'public int Sample.count(int value)'],
    "cs": ['interface Reader', 'public string Read(int value)', 'class Sample : Base, Reader',
           'const int LIMIT', 'public Sample(int value)', 'public string Read(int value = 2)',
           'protected static void Hidden(params string[] values)'],
    "ex": ['defmodule Sample', r'def read(value \\ 2)', 'defp hidden(value)', 'defmacro build(value)'],
    "go": ['struct Sample', 'interface Reader', 'func Read(value int) string',
           'func Sample.Read(value int) string', 'func greet(first, second string) (string, error)'],
    "kt": ['interface Reader', 'public fun read(value: Int): String', 'class Sample : Reader',
           'public constructor(value: Int)', 'public override fun read(value: Int): String',
           'internal fun hidden(value: Int = 2): Unit', 'object Settings', 'const val LIMIT: Int'],
    "lua": ['function greet(name)', 'function Sample:read(value)', 'function Sample.build(value)'],
    "rb": ['module Services', 'class Sample < Base', 'LIMIT', 'def initialize(value)',
           'def read(value = 2)', 'def self.build(value)', 'def hidden(value)'],
    "rs": ['struct Sample', 'trait Reader', 'const LIMIT: i32', 'pub fn read(&self, value: i32) -> String',
           'pub fn Sample.read(&self, value: i32) -> String', 'fn Sample.hidden(&self)',
           'pub async fn greet(value: i32) -> String'],
    "scala": ['trait Reader', 'abstract def read(value: Int): String', 'class Sample extends Base with Reader',
              'val LIMIT: Int', 'def this(value: Int)', 'override final def read(value: Int): String',
              'def hidden(value: Int = 2): Unit', 'def combine(first: Int)(second: String): String'],
    "swift": ['protocol Reader', 'public func read(value: Int) -> String', 'class Sample : Base, Reader',
              'static let LIMIT: Int', 'public init(value: Int)', 'public func read(value: Int = 2) -> String',
              'private func hidden(value: Int) async throws -> String',
              'public func Sample.build(value: Int) -> String'],
}
HANDLERS = create_default_handlers()


# Request: "Verify output for each language" -> Test: fixtures have valid grammar.
@pytest.mark.parametrize("handler", HANDLERS, ids=lambda handler: handler.extension)
def test_language_fixture_has_valid_grammar(handler):
    source = (CODE / f"sample.{handler.extension}").read_bytes()
    assert not handler.get_parser().parse(source).root_node.has_error


# Request: "Improve structural output errors" -> Test: exact reviewed declaration sequences.
@pytest.mark.parametrize("handler", HANDLERS, ids=lambda handler: handler.extension)
def test_native_structure_matches_reviewed_declarations(handler):
    source = (CODE / f"sample.{handler.extension}").read_bytes()
    root = handler.get_parser().parse(source).root_node
    lines = AstWalker(handler).walk(root, source)
    assert [line.strip() for line in lines if line.strip()] == EXPECTED[handler.extension]


# Request: "Verify output for each language" -> Test: no registered handler is omitted.
def test_language_fixture_coverage_matches_registry():
    assert set(EXPECTED) == {handler.extension for handler in HANDLERS}
    assert {path.suffix[1:] for path in CODE.glob("sample.*")} == set(EXPECTED)


# Request: "Improve structural output errors" -> Test: each fixture reaches every document formatter.
@pytest.mark.parametrize("handler", HANDLERS, ids=lambda handler: handler.extension)
@pytest.mark.parametrize("output_format", ["text", "plantuml", "mermaid"])
def test_language_structure_generates_document(handler, output_format):
    result = create_generator(GeneratorConfig(enable_comment=False, format=output_format)).generate_with_report(
        [str(CODE / f"sample.{handler.extension}")])
    assert result.processed_file_count == 1
    assert result.document.strip()
    if output_format == 'text':
        expected = CODE.parent / 'output' / f'sample.{handler.extension}.txt'
        assert result.document == expected.read_text(encoding='utf-8')


# Request: "Improve structural output errors" -> Test: access filtering agrees with source visibility.
@pytest.mark.parametrize("extension", ["js", "ts", "tsx", "java", "php", "cpp", "cs", "kt", "rb", "rs", "scala", "swift"])
def test_language_structure_hides_nonpublic_methods(extension):
    output = create_generator(GeneratorConfig(enable_comment=False, public_only=True)).generate([str(CODE / f"sample.{extension}")])
    assert "hidden(" not in output
    assert "Hidden(" not in output


# Request: "Improve structural output errors" -> Test: simple outlines keep declared signature parts.
@pytest.mark.parametrize(("extension", "expected"), [
    ('php', '[public] read(?string $value = null): ?string'),
    ('ts', '[protected] hidden(value: number = 2): void'),
    ('tsx', '[public] read(value?: number): string'),
    ('cs', '[protected, static] Hidden(params string[] values): void'),
    ('kt', '[internal] hidden(value: Int = 2): Unit'),
    ('swift', '[public] read(value: Int = 2) -> String'),
    ('scala', '[public] combine(first: Int)(second: String): String'),
    ('java', 'class Sample(Base, Reader):'),
    ('js', '[public, async] load(value = "a  b")'),
    ('js', '[private] #hidden()'),
])
def test_simple_structure_preserves_signature_parts(extension, expected):
    output = create_generator(GeneratorConfig(enable_comment=False, style='simple')).generate([str(CODE / f'sample.{extension}')])
    assert expected in output


# Request: "Verify output for each language" -> Test: source declarations reach diagram metadata intact.
@pytest.mark.parametrize(("extension", "expected"), [
    ('cs', 'Hidden(params string[] values)'),
    ('swift', 'read(value: Int = 2)'),
    ('scala', 'combine(first: Int)(second: String)'),
    ('php', 'LIMIT'),
    ('js', 'read(value: number)'),
])
@pytest.mark.parametrize('output_format', ['plantuml', 'mermaid'])
def test_diagram_structure_preserves_signature_parts(extension, expected, output_format):
    if output_format == 'mermaid':
        expected = expected.replace('[]', '~~')
    output = create_generator(GeneratorConfig(enable_comment=False, format=output_format)).generate([str(CODE / f'sample.{extension}')])
    assert expected in output


# Request: "Improve structural output errors" -> Test: constructors with work are never treated as trivial.
@pytest.mark.parametrize('body', ['self.value = 1', 'super().__init__()', 'configure()'])
def test_python_constructor_with_work_is_retained(tmp_path, body):
    path = tmp_path / 'sample.py'
    path.write_text(f'class Sample:\n    def __init__(self):\n        {body}\n', encoding='utf-8')
    assert 'def __init__(self):' in create_generator(GeneratorConfig(enable_comment=False)).generate([str(path)])


# Request: "Verify output for each language" -> Test: every registered suffix selects its grammar.
@pytest.mark.parametrize(('extension', 'canonical'), [
    (extension, handler.extension) for handler in HANDLERS for extension in handler.extensions
])
def test_language_structure_dispatches_registered_suffix(tmp_path, extension, canonical):
    path = tmp_path / f'sample.{extension}'
    path.write_bytes((CODE / f'sample.{canonical}').read_bytes())
    result = create_generator(GeneratorConfig(enable_comment=False)).generate_with_report([str(path)])
    assert result.processed_file_count == 1
    for declaration in EXPECTED[canonical]:
        assert declaration in result.document


# Request: "Improve structural output errors" -> Test: sibling defaults stay with their own parameters.
@pytest.mark.parametrize(('extension', 'source', 'expected'), [
    ('kt', 'fun read(first: Int = 1, second: String = "a  b"): String = second',
     'read(first: Int = 1, second: String = "a  b"): String'),
    ('swift', 'func read(first: Int = 1, second: String = "a  b") -> String { return second }',
     'read(first: Int = 1, second: String = "a  b") -> String'),
    ('cs', 'class Sample { public void Read(int first = 1, params string[] rest) {} }',
     'Read(int first = 1, params string[] rest)'),
])
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_language_structure_keeps_multiple_parameter_defaults(tmp_path, extension, source, expected, style):
    path = tmp_path / f'sample.{extension}'
    path.write_text(source, encoding='utf-8')
    assert expected in create_generator(GeneratorConfig(enable_comment=False, style=style)).generate([str(path)])


# Request: "Add samples and check errors again" -> Test: every new sample has valid grammar.
@pytest.mark.parametrize('handler', [handler for handler in HANDLERS
                                   if (CODE / f'edge-cases.{handler.extension}').exists()],
                         ids=lambda handler: handler.extension)
def test_language_edge_fixture_has_valid_grammar(handler):
    source = (CODE / f'edge-cases.{handler.extension}').read_bytes()
    assert not handler.get_parser().parse(source).root_node.has_error


# Request: "Check errors and omissions again" -> Test: all constants in one declaration are emitted.
@pytest.mark.parametrize('extension', ['php', 'java', 'cs'])
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_language_structure_keeps_all_constant_declarators(extension, style):
    output = create_generator(GeneratorConfig(enable_comment=False, style=style)).generate([str(CODE / f'edge-cases.{extension}')])
    assert output.count('FIRST') == 1
    assert output.count('SECOND') == 1


# Request: "Check errors and omissions again" -> Test: JSDoc types apply to defaulted parameters.
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_javascript_default_parameter_keeps_jsdoc_type(style):
    output = create_generator(GeneratorConfig(enable_comment=False, style=style)).generate([str(CODE / 'edge-cases.js')])
    assert 'read(value: number = 2)' in output


# Request: "Check errors and omissions again" -> Test: grouped Go parameters retain every typed binding.
def test_go_grouped_parameters_keep_each_binding():
    handler = next(handler for handler in HANDLERS if handler.extension == 'go')
    source = (CODE / 'edge-cases.go').read_bytes()
    root = handler.get_parser().parse(source).root_node
    function = next(node for node in root.named_children if handler.is_function_node(node))
    assert handler.parameters(function, source) == {'first': '*Sample', 'second': '*Sample'}


# Request: "Check errors and omissions again" -> Test: behavior-changing source modifiers survive.
@pytest.mark.parametrize(('extension', 'style', 'expected'), [
    ('swift', 'auto', 'class func read(value: Int) -> Int'),
    ('swift', 'simple', '[public, class] read(value: Int) -> Int'),
    ('rs', 'auto', 'pub unsafe fn read(value: i32) -> i32'),
    ('rs', 'simple', '[unsafe] read(value: i32) -> i32'),
])
def test_language_structure_keeps_behavioral_modifiers(extension, style, expected):
    output = create_generator(GeneratorConfig(enable_comment=False, style=style)).generate([str(CODE / f'edge-cases.{extension}')])
    assert expected in output
