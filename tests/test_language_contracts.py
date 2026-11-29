"""Check consistent source interpretation through the shared handler interface."""

from pathlib import Path

import pytest

from tskel.ast_walker import AstWalker
from tskel import GeneratorConfig, create_generator
from tskel.language_handlers import create_default_handlers


CODE = Path(__file__).parent / 'testdata' / 'code'
HANDLERS = {handler.extension: handler for handler in create_default_handlers()}
CONTRACTS = sorted(CODE.glob('contracts.*'))


# Request: check each language class's consistency using actual grammar fixtures.
@pytest.mark.parametrize('path', CONTRACTS, ids=lambda path: path.suffix[1:])
def test_contract_fixture_has_valid_grammar(path):
    handler = HANDLERS[path.suffix[1:]]
    assert not handler.get_parser().parse(path.read_bytes()).root_node.has_error


# Request: correct inconsistencies between native and simple structural output.
@pytest.mark.parametrize(('extension', 'style', 'expected'), [
    ('py', 'auto', 'async def read(self, value: int) -> int:'),
    ('py', 'simple', '[public, async] read(self, value: int) -> int'),
    ('js', 'auto', 'static async read(value)'),
    ('js', 'simple', '[public, static, async] read(value)'),
    ('ts', 'auto', 'public static async read(value: number): Promise<number>'),
    ('ts', 'simple', '[public, static, async] read(value: number): Promise<number>'),
    ('tsx', 'auto', 'public static async read(value: number): Promise<number>'),
    ('tsx', 'simple', '[public, static, async] read(value: number): Promise<number>'),
    ('php', 'auto', 'public function read(A&B $value): A&B'),
    ('php', 'simple', '[public] read(A&B $value): A&B'),
    ('java', 'auto', 'public void read(final int values[])'),
    ('java', 'simple', '[public] read(final int values[]): void'),
    ('cs', 'auto', 'internal void Hidden()'),
    ('cs', 'simple', '[internal] Hidden()'),
    ('swift', 'auto', 'internal func hidden()'),
    ('swift', 'simple', '[internal] hidden()'),
])
def test_handler_preserves_declared_signature_parts(extension, style, expected):
    handler = HANDLERS[extension]
    source = (CODE / f'contracts.{extension}').read_bytes()
    root = handler.get_parser().parse(source).root_node
    assert expected in '\n'.join(AstWalker(handler, style=style).walk(root, source))


# Request: check that public filtering agrees with the source's explicit access.
@pytest.mark.parametrize('extension', ['cs', 'swift'])
@pytest.mark.parametrize('output_format', ['text', 'plantuml', 'mermaid'])
def test_public_filter_omits_explicit_internal_methods(extension, output_format):
    output = create_generator(GeneratorConfig(enable_comment=False, public_only=True, format=output_format)).generate(
        [str(CODE / f'contracts.{extension}')])
    assert 'hidden(' not in output.lower()
    assert 'read(' in output.lower()


# Request: validate the common public-method contract across all registered handlers.
@pytest.mark.parametrize('extension', HANDLERS)
def test_public_predicate_matches_structural_visibility(extension):
    handler = HANDLERS[extension]
    paths = [CODE / f'sample.{extension}', CODE / f'contracts.{extension}']
    for path in paths:
        if not path.exists():
            continue
        source = path.read_bytes()
        root = handler.get_parser().parse(source).root_node
        for node in handler.descendants(root):
            if handler.is_function_node(node):
                assert handler.is_public_method(node, source) == (
                    handler.get_structure_visibility(node, source) == 'public')


# Request: keep each language's module-import interpretation in its own syntax rules.
def test_lua_does_not_inherit_ruby_require_relative_syntax():
    handler = HANDLERS['lua']
    source = (CODE / 'contracts.lua').read_bytes()
    root = handler.get_parser().parse(source).root_node
    bindings = [binding for node in handler.descendants(root)
                for binding in handler.get_import_bindings(node, source)]
    assert bindings == [('', '', 'repo')]


# Request: check constructor interpretation through the polymorphic handler contract.
@pytest.mark.parametrize(('extension', 'expected'), [
    ('js', [True, False, False]), ('ts', [True, False]), ('tsx', [True, False])])
def test_constructor_name_does_not_turn_free_function_into_constructor(extension, expected):
    handler = HANDLERS[extension]
    source = (CODE / f'contracts.{extension}').read_bytes()
    root = handler.get_parser().parse(source).root_node
    constructors = [handler.parse_function(node, source).is_constructor
                    for node in handler.descendants(root) if handler.is_function_node(node)
                    and handler.extract_name(node, source) == 'constructor']
    assert constructors == expected


# Request: correct inconsistent constructor keywords without changing parser selection.
@pytest.mark.parametrize('extension', ['js', 'ts', 'tsx'])
def test_free_function_named_constructor_keeps_function_keyword(extension):
    output = create_generator(GeneratorConfig(enable_comment=False)).generate([str(CODE / f'contracts.{extension}')])
    assert 'function constructor(value' in output


# Request: check C++ constructor metadata against the same declaration contract as other languages.
def test_cpp_constructor_metadata_matches_source_declarations():
    handler = HANDLERS['cpp']
    source = (CODE / 'contracts.cpp').read_bytes()
    root = handler.get_parser().parse(source).root_node
    declarations = [handler.parse_function(node, source)
                    for node in handler.descendants(root) if handler.is_function_node(node)]
    assert [(member.name, member.is_constructor) for member in declarations] == [
        ('Sample', True), ('Sample', True), ('~Sample', False), ('read', False), ('Sample.Sample', True)]


# Request: correct omitted class constructor declarations.
def test_cpp_constructor_prototype_is_extracted():
    output = create_generator(GeneratorConfig(enable_comment=False)).generate([str(CODE / 'contracts.cpp')])
    assert 'public Sample(double value)' in output


# Request: keep class constructor interpretation distinct from ordinary static methods.
def test_javascript_static_constructor_name_keeps_method_visibility():
    output = create_generator(GeneratorConfig(enable_comment=False, style='simple')).generate([str(CODE / 'contracts.js')])
    assert '[public, static] constructor(value)' in output
