"""Exercise representative language syntax through real parsers and formatters."""

from pathlib import Path
import re

import pytest

from tskel.ast_walker import AstWalker
from tskel import GeneratorConfig, create_generator
from tskel.file_processor import ExtractionResult
from tskel.language_handlers import create_default_handlers
from tskel.output.diagram_graph import DiagramGraphBuilder
from tskel.relation.relation_models import RelationConfigure
from tskel.structure_extractor import StructureExtractor


CODE = Path(__file__).parent / 'testdata' / 'code'
HANDLERS = {handler.extension: handler for handler in create_default_handlers()}
METHOD_NAMES = {
    'py': ['public_read', '_protected_read', '__private_read', 'public_static', '__private_static', 'create', 'abstract_read', 'value'],
    'js': ['public_read', '#private_read', 'public_static', '#private_static', 'load', 'value', 'value'],
    'ts': ['public_read', 'load', 'public_read', 'protected_read', 'private_read', 'public_static', 'private_static', 'abstract_read', 'load', 'value', 'value', 'generic_read', 'generic_read'],
    'tsx': ['public_read', 'load', 'public_read', 'protected_read', 'private_read', 'public_static', 'private_static', 'abstract_read', 'load', 'value', 'value', 'View', 'generic_read', 'generic_read'],
    'java': ['public_read', 'public_read', 'protected_read', 'private_read', 'package_read', 'public_static', 'private_static', 'abstract_read', 'final_read', 'generic_read', 'generic_read'],
    'php': ['public_read', 'public_read', 'protected_read', 'private_read', 'public_static', 'private_static', 'abstract_read', 'final_read'],
    'cs': ['public_read', 'public_read', 'protected_read', 'private_read', 'internal_read', 'public_static', 'private_static', 'abstract_read', 'virtual_read'],
    'cpp': ['public_read', 'public_read', 'public_static', 'abstract_read', 'final_read', 'protected_read', 'private_read', 'private_static'],
    'c': ['public_read', 'private_read', 'private_static'],
    'kt': ['read_contract', 'public_read', 'protected_read', 'private_read', 'internal_read', 'abstract_read', 'read_contract', 'virtual_read', 'public_static', 'private_static'],
    'swift': ['public_read', 'public_read', 'private_read', 'file_read', 'internal_read', 'public_static', 'private_static', 'class_read', 'final_read'],
    'scala': ['public_static', 'private_static', 'public_read', 'public_read', 'protected_read', 'private_read', 'abstract_read', 'final_read'],
    'rb': ['public_read', 'self.public_static', 'protected_read', 'private_read', 'final_read'],
    'rs': ['read_contract', 'Sample.read_contract', 'Sample.public_read', 'Sample.private_read', 'Sample.internal_read', 'Sample.public_static', 'Sample.private_static', 'Sample.constant_read', 'Sample.unsafe_read'],
    'go': ['PublicRead', 'Sample.PublicRead', 'Sample.private_read', 'PublicStatic', 'private_static'],
    'ex': ['public_read', 'private_read', 'public_static', 'private_static', 'build', 'private_macro'],
    'lua': ['Sample:public_read', 'Sample.public_static', 'private_read', 'private_static'],
    'html': [],
    'css': [],
}
CONSTANTS = {
    'py': ['PUBLIC_LIMIT', '_PROTECTED_LIMIT', '__PRIVATE_LIMIT'],
    'js': ['PUBLIC_LIMIT', '#PRIVATE_LIMIT'],
    'ts': ['PUBLIC_LIMIT', 'PROTECTED_LIMIT', 'PRIVATE_LIMIT'],
    'tsx': ['PUBLIC_LIMIT', 'PROTECTED_LIMIT', 'PRIVATE_LIMIT'],
    'java': ['PUBLIC_LIMIT', 'PROTECTED_LIMIT', 'PRIVATE_LIMIT'],
    'php': ['PUBLIC_LIMIT', 'PROTECTED_LIMIT', 'PRIVATE_LIMIT'],
    'cs': ['PUBLIC_LIMIT', 'PROTECTED_LIMIT', 'PRIVATE_LIMIT', 'READONLY_LIMIT'],
    'cpp': ['PUBLIC_LIMIT', 'SECOND_LIMIT', 'FIRST_GROUPED_LIMIT', 'SECOND_GROUPED_LIMIT', 'PROTECTED_LIMIT', 'PRIVATE_LIMIT'],
    'kt': ['PUBLIC_LIMIT', 'PRIVATE_LIMIT'],
    'swift': ['PUBLIC_LIMIT', 'PRIVATE_LIMIT'],
    'scala': ['PUBLIC_LIMIT', 'PRIVATE_LIMIT'],
    'rb': ['PUBLIC_LIMIT', 'PRIVATE_LIMIT'],
    'rs': ['PUBLIC_LIMIT', 'PRIVATE_LIMIT'],
}
SIGNATURES = [
    ('py', 'def __private_read(self) -> None:', '[private] __private_read(self) -> None'),
    ('py', 'def public_static(value: int) -> int:', '[public, static] public_static(value: int) -> int'),
    ('py', '@classmethod', '[public, classmethod] create(cls, value: int) -> int'),
    ('py', '@abstractmethod', '[public, abstract] abstract_read(self) -> int'),
    ('js', 'static public_static(value)', '[public, static] public_static(value)'),
    ('js', 'static #private_static(value)', '[private, static] #private_static(value)'),
    ('js', 'get value()', '[public, get] value()'),
    ('js', 'set value(value)', '[public, set] value(value)'),
    ('ts', 'public static public_static(value: number): number', '[public, static] public_static(value: number): number'),
    ('ts', 'private static private_static(value: number): number', '[private, static] private_static(value: number): number'),
    ('ts', 'public abstract abstract_read(): number', '[public, abstract] abstract_read(): number'),
    ('ts', 'public get value(): number', '[public, get] value(): number'),
    ('tsx', 'public static public_static(value: number): number', '[public, static] public_static(value: number): number'),
    ('tsx', 'public set value(value: number)', '[public, set] value(value: number)'),
    ('java', 'void package_read()', '[package] package_read(): void'),
    ('java', 'public static int public_static(int value)', '[public, static] public_static(int value): int'),
    ('java', 'public final int final_read(String... values)', '[public, final] final_read(String... values): int'),
    ('php', 'public static function public_static(int $value): int', '[public, static] public_static(int $value): int'),
    ('php', 'private static function private_static(int $value): int', '[private, static] private_static(int $value): int'),
    ('php', 'public final function final_read(string ...$values): int', '[public, final] final_read(string ...$values): int'),
    ('cs', 'public static int public_static(int value)', '[public, static] public_static(int value): int'),
    ('cs', 'public virtual int virtual_read(params string[] values)', '[public, virtual] virtual_read(params string[] values): int'),
    ('cpp', 'public static int public_static(int value)', '[public, static] public_static(int value): int'),
    ('cpp', 'public virtual int final_read() final', '[public, virtual, final] final_read(): int'),
    ('cpp', 'public abstract int abstract_read() const', '[public, const, abstract] abstract_read(): int'),
    ('c', 'static inline int private_static(const int *values, int count)', '[static, inline] private_static(const int *values, int count): int'),
    ('kt', 'public fun public_static(value: Int): Int', '[public] public_static(value: Int): Int'),
    ('kt', 'private fun private_static(value: Int): Int', '[private] private_static(value: Int): Int'),
    ('kt', 'public open fun virtual_read(vararg values: String): Int', '[public, open] virtual_read(vararg values: String): Int'),
    ('swift', 'public static func public_static(value: Int) -> Int', '[public, static] public_static(value: Int) -> Int'),
    ('swift', 'private static func private_static(value: Int) -> Int', '[private, static] private_static(value: Int) -> Int'),
    ('swift', 'public final func final_read(_ values: String...) -> Int', '[public, final] final_read(_ values: String...) -> Int'),
    ('scala', 'final def final_read(values: String*): Int', '[public, final] final_read(values: String*): Int'),
    ('rb', 'def self.public_static(value)', '[public, static] public_static(value)'),
    ('rb', 'def protected_read()', '[protected] protected_read()'),
    ('rs', 'pub fn Sample.constant_read(value: i32) -> i32', '[const] Sample.constant_read(value: i32) -> i32'),
    ('rs', 'fn Sample.internal_read(&self)', 'Sample.internal_read(&self)'),
    ('go', 'func Sample.PublicRead(value int) int', 'Sample.PublicRead(value int): int'),
    ('ex', r'def public_read(value \\ 1)', r'[public] public_read(value \\ 1)'),
    ('ex', 'defmacrop private_macro(value)', '[private] private_macro(value)'),
    ('lua', 'function Sample.public_static(value)', 'Sample.public_static(value)'),
]


def _tree(extension):
    """Read a fixture and parse it with its registered language grammar."""
    source = (CODE / f'syntax.{extension}').read_bytes()
    handler = HANDLERS[extension]
    return handler, source, handler.get_parser().parse(source).root_node


# Request: representative syntax for each language -> Test: every registered grammar has a valid sample.
@pytest.mark.parametrize('extension', HANDLERS)
def test_representative_fixture_has_valid_grammar(extension):
    _, _, root = _tree(extension)
    assert not root.has_error


# Request: check missing output -> Test: every reviewed method appears once in source order, including accessors.
@pytest.mark.parametrize('extension', HANDLERS)
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_representative_method_sequence(extension, style):
    handler, source, root = _tree(extension)
    actual = []
    for line in AstWalker(handler, style=style).walk(root, source):
        if line.strip().startswith(('class ', 'interface ', 'struct ', 'trait ', 'protocol ', 'module ', 'object ', 'defmodule ')):
            continue
        match = re.search(r'([\w#]+(?:[.:][\w#]+)*)\(', line)
        if match is not None:
            actual.append(match.group(1))
    expected = METHOD_NAMES[extension]
    if extension == 'rb' and style == 'simple':
        expected = [name.removeprefix('self.') for name in expected]
    assert actual == expected


# Request: check the output -> Test: modifiers and parameter syntax survive both text styles.
@pytest.mark.parametrize(('extension', 'native', 'simple'), SIGNATURES)
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_representative_signature(extension, native, simple, style):
    handler, source, root = _tree(extension)
    lines = [line.strip() for line in AstWalker(handler, style=style).walk(root, source)]
    assert (native if style == 'auto' else simple) in lines


# Request: add const patterns -> Test: every class/associated constant is emitted exactly once.
@pytest.mark.parametrize('extension', CONSTANTS)
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_representative_constants(extension, style):
    handler, source, root = _tree(extension)
    lines = AstWalker(handler, style=style).walk(root, source)
    for name in CONSTANTS[extension]:
        assert sum(any(word.rstrip(':').rsplit('.', 1)[-1] == name for word in line.split())
                   for line in lines) == 1
    assert not any('901' in line or '101' in line or '103' in line for line in lines)


# Request: check output validity -> Test: ordinary fields and top-level constants stay out of text outlines.
@pytest.mark.parametrize('extension', HANDLERS)
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_representative_text_omits_nonstructural_values(extension, style):
    handler, source, root = _tree(extension)
    output = '\n'.join(AstWalker(handler, style=style).walk(root, source))
    assert 'mutable_field' not in output
    assert 'TOP_LEVEL' not in output
    if extension in {'html', 'css'}:
        assert not output


# Request: check private/public patterns -> Test: filtering removes restricted methods in every formatter.
@pytest.mark.parametrize('extension', ['py', 'js', 'ts', 'tsx', 'java', 'php', 'cs', 'cpp', 'kt', 'swift', 'scala', 'rb', 'rs', 'go', 'ex'])
@pytest.mark.parametrize('output_format', ['text', 'plantuml', 'mermaid'])
def test_representative_public_method_filter(extension, output_format):
    output = create_generator(GeneratorConfig(enable_comment=False, public_only=True, format=output_format)).generate(
        [str(CODE / f'syntax.{extension}')])
    restricted = ['private_read(', 'protected_read(', 'internal_read(', 'package_read(', 'file_read(']
    if extension != 'go':
        restricted.append('private_static(')
    for name in restricted:
        assert name not in output
    if extension not in {'ex'} or output_format == 'text':
        assert ('PublicRead(' if extension == 'go' else 'public_read(') in output


# Request: check each language's output -> Test: all representative fixtures reach all formatters.
@pytest.mark.parametrize('extension', HANDLERS)
@pytest.mark.parametrize('output_format', ['text', 'plantuml', 'mermaid'])
def test_representative_generation(extension, output_format):
    report = create_generator(GeneratorConfig(enable_comment=False, format=output_format)).generate_with_report(
        [str(CODE / f'syntax.{extension}')])
    assert report.processed_file_count == 1
    assert report.document.strip()


# Request: verify static/const interpretation -> Test: diagrams retain static flags only where declared or implied.
@pytest.mark.parametrize('extension', ['py', 'js', 'ts', 'tsx', 'java', 'php', 'cs', 'cpp', 'swift', 'rs'])
def test_representative_diagram_metadata(extension):
    handler, source, root = _tree(extension)
    structure = StructureExtractor(handler, set()).extract(root, source)
    methods = [member for container in structure.classes for member in container.members if not member.is_attribute]
    static_name = 'public_static'
    member = next(member for member in methods if member.name == static_name)
    assert member.visibility == 'public'
    assert ('static' in member.modifiers) == (extension != 'rs')
    if extension == 'rs':
        member = next(member for member in methods if member.name == 'internal_read')
        assert member.visibility == 'internal'


# Request: check private/public constants -> Test: access metadata matches each declaration.
@pytest.mark.parametrize('extension', ['py', 'js', 'ts', 'tsx', 'java', 'php', 'cs', 'cpp', 'swift', 'rb', 'rs'])
def test_representative_constant_visibility(extension):
    handler, source, root = _tree(extension)
    members = [member for node in handler.descendants(root)
               if node.type in handler.const_node_types and handler.format_const(node, source)
               for member in handler.parse_attributes(node, source)]
    private_name = {'py': '__PRIVATE_LIMIT', 'js': '#PRIVATE_LIMIT'}.get(extension, 'PRIVATE_LIMIT')
    member = next(member for member in members if member.name.rsplit('.', 1)[-1] == private_name)
    assert member.visibility == 'private'
    member = next(member for member in members if member.name.rsplit('.', 1)[-1] == 'PUBLIC_LIMIT')
    assert member.visibility == 'public'


INHERITANCE = [
    ('py', 'class Sample(Base, Reader):', 'class Sample(Base, Reader):', ('Base', 'Reader')),
    ('js', 'class Sample extends Base', 'class Sample(Base):', ('Base',)),
    ('ts', 'class Sample extends Base implements ExtendedReader', 'class Sample(Base, ExtendedReader):', ('Base', 'ExtendedReader')),
    ('tsx', 'class Sample extends Base implements ExtendedReader', 'class Sample(Base, ExtendedReader):', ('Base', 'ExtendedReader')),
    ('java', 'class Sample extends Base implements ExtendedReader', 'class Sample(Base, ExtendedReader):', ('Base', 'ExtendedReader')),
    ('php', 'class Sample extends Base implements ExtendedReader', 'class Sample(Base, ExtendedReader):', ('Base', 'ExtendedReader')),
    ('cs', 'class Sample : Base, ExtendedReader', 'class Sample(Base, ExtendedReader):', ('Base', 'ExtendedReader')),
    ('cpp', 'class Sample : Base, Reader', 'class Sample(Base, Reader):', ('Base', 'Reader')),
    ('kt', 'class Sample : Base, Reader', 'class Sample(Base, Reader):', ('Base', 'Reader')),
    ('swift', 'class Sample : Base, ExtendedReader', 'class Sample(Base, ExtendedReader):', ('Base', 'ExtendedReader')),
    ('scala', 'class Sample extends Base with ExtendedReader', 'class Sample(Base, ExtendedReader):', ('Base', 'ExtendedReader')),
    ('rb', 'class Sample < Base', 'class Sample(Base):', ('Base',)),
]


# Request: add extends/implements syntax -> Test: text retains all declared parents.
@pytest.mark.parametrize(('extension', 'native', 'simple', 'parents'), INHERITANCE)
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_representative_inheritance_outline(extension, native, simple, parents, style):
    handler, source, root = _tree(extension)
    assert (native if style == 'auto' else simple) in AstWalker(handler, style=style).walk(root, source)


# Request: verify extends/implements output -> Test: diagram edges resolve to the declared local types.
@pytest.mark.parametrize(('extension', 'native', 'simple', 'parents'), INHERITANCE)
def test_representative_inheritance_graph(extension, native, simple, parents):
    handler, source, root = _tree(extension)
    structure = StructureExtractor(handler, set()).extract(root, source)
    sample = next(container for container in structure.classes if container.name == 'Sample')
    assert sample.bases == parents
    result = ExtractionResult(f'syntax.{extension}', [], [], False, [], len(source), structure=structure)
    graph = DiagramGraphBuilder().build([(result, result.file_name)], RelationConfigure())
    names = {node.identifier: node.declaration.name for node in graph.nodes}
    edges = {(names[edge.source], names[edge.target]) for edge in graph.edges if edge.kind == 'inheritance'}
    assert {target for owner, target in edges if owner == 'Sample'} == set(parents)
    if extension in {'ts', 'tsx', 'java', 'php', 'cs', 'scala', 'swift'}:
        assert ('ExtendedReader', 'Reader') in edges


# Request: consider each language's implementation syntax -> Test: Rust trait bounds and explicit impl edges survive.
def test_rust_explicit_implementation_graph():
    handler, source, root = _tree('rs')
    structure = StructureExtractor(handler, set()).extract(root, source)
    result = ExtractionResult('syntax.rs', [], [], False, [], len(source), structure=structure)
    graph = DiagramGraphBuilder().build([(result, result.file_name)], RelationConfigure())
    names = {node.identifier: node.declaration.name for node in graph.nodes}
    assert {(names[edge.source], names[edge.target]) for edge in graph.edges} == {
        ('Sample', 'Reader'), ('Sample', 'ExtendedReader'), ('ExtendedReader', 'Reader')}


# Request: consider language-specific inheritance -> Test: Go interface embedding does not invent struct implementation.
def test_go_interface_embedding_graph():
    handler, source, root = _tree('go')
    structure = StructureExtractor(handler, set()).extract(root, source)
    result = ExtractionResult('syntax.go', [], [], False, [], len(source), structure=structure)
    graph = DiagramGraphBuilder().build([(result, result.file_name)], RelationConfigure())
    names = {node.identifier: node.declaration.name for node in graph.nodes}
    assert {(names[edge.source], names[edge.target]) for edge in graph.edges} == {('ExtendedReader', 'Reader')}


# Request: extends/implements patterns -> Test: generic base arguments and multiple interfaces stay separate.
@pytest.mark.parametrize(('extension', 'type_name'), [('ts', 'string'), ('tsx', 'string'), ('java', 'String')])
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_generic_multiple_inheritance(extension, type_name, style):
    handler, source, root = _tree(extension)
    lines = AstWalker(handler, style=style).walk(root, source)
    bases = f'GenericBase<{type_name}>'
    reader = f'GenericReader<{type_name}>'
    expected = (f'class GenericSample extends {bases} implements {reader}, Writer' if style == 'auto'
                else f'class GenericSample({bases}, {reader}, Writer):')
    assert expected in lines
    structure = StructureExtractor(handler, set()).extract(root, source)
    generic = next(container for container in structure.classes if container.name == 'GenericSample')
    assert generic.bases == (bases, reader, 'Writer')
