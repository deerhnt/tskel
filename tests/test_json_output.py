"""Verify the structured JSON contract through real extraction and CLI paths."""

import json
from pathlib import Path

import pytest


@pytest.mark.parametrize('level', [1, 3, 5])
def test_configured_title_in_json_meta(tmp_path: Path, level: int):
    source = tmp_path / 'repo.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    config = tmp_path / 'settings.json'
    config.write_text(json.dumps({'title': 'Project Example'}), encoding='utf-8')
    result = generate_from_args([str(source), '--config', str(config), '--json', '--json_level', str(level)])
    assert json.loads(result.document)['meta'] == {'title': 'Project Example'}


def test_configured_title_heads_text_output(tmp_path: Path):
    source = tmp_path / 'repo.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    config = tmp_path / 'settings.json'
    config.write_text(json.dumps({'title': 'Project'}), encoding='utf-8')
    result = generate_from_args([str(source), '--config', str(config)])
    assert result.document.startswith('# Project\n\n## repo.py')


def test_yaml_title_applies_to_json(tmp_path: Path):
    source = tmp_path / 'repo.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    config = tmp_path / 'settings.yaml'
    config.write_text('title: YAML project\n', encoding='utf-8')
    result = generate_from_args([str(source), '--config', str(config), '--json'])
    assert json.loads(result.document)['meta']['title'] == 'YAML project'


def test_title_applies_to_partition_documents(tmp_path: Path):
    source = tmp_path / 'source'
    source.mkdir()
    (source / 'repo.py').write_text('class Repo: pass\n', encoding='utf-8')
    config = tmp_path / 'settings.json'
    config.write_text(json.dumps({'title': 'Project'}), encoding='utf-8')
    result = generate_from_args([str(source), '--config', str(config), '--segment=1'])
    assert result.document.startswith('# Project\n\n')
    assert result.partitions and all(part.document.startswith('# Project\n\n') for part in result.partitions)


@pytest.mark.parametrize('value', ['', None, 3, True])
def test_title_rejects_non_string_or_empty_values(tmp_path: Path, value):
    config = tmp_path / 'settings.json'
    config.write_text(json.dumps({'title': value}), encoding='utf-8')
    with pytest.raises(ValueError, match="title.*non-empty string"):
        generate_from_args(['--config', str(config)])

from tskel import ContextGenerator, GeneratorConfig, PythonHandler, cli, create_generator, generate_from_args
from tskel.relation.relation_models import RelationConfigure
from tskel.relation.relation_resolver import RelationResolver


# Request: Replace the formatted outline with detailed, style-independent JSON.
@pytest.mark.parametrize('style', ['auto', 'simple', 'python'])
@pytest.mark.parametrize('relations', [False, True])
def test_json_preserves_structured_metadata(tmp_path: Path, style: str, relations: bool):
    source = tmp_path / 'sample.py'
    source.write_text('class Cache: pass\nclass Greeter:\n def greet(self, name: str) -> str:\n  """Hello café."""\n  return Cache()\n', encoding='utf-8')
    settings = dict(style=style, relation=RelationConfigure(enable=relations))
    generator = create_generator(GeneratorConfig(format='json', **settings))

    result = generator.generate_with_report([str(source)])
    payload = json.loads(result.document)
    entry, = payload['files']

    assert payload['schema_version'] == 2
    assert set(entry) == {'path', 'language', 'is_entry', 'class_names', 'comments', 'declarations',
                          'comment_tags', 'find_results', 'exports'}
    assert entry['language'] == 'py'
    assert entry['path'] == 'sample.py'
    assert entry['is_entry'] is False
    assert entry['class_names'] == ['Cache', 'Greeter']
    cache, greeter = entry['declarations']
    assert cache['name'] == 'Cache'
    method, = greeter['members']
    assert method['qualified_name'] == 'Greeter.greet'
    assert method['comments'] == ['Hello café.']
    assert method['return_type'] == 'str'
    assert payload['relations'] == ([{
        'kind': 'create_instance',
        'source': {'path': 'sample.py', 'qualified_name': 'Greeter.greet', 'start_byte': source.read_bytes().index(b'def greet')},
        'target': {'path': 'sample.py', 'qualified_name': 'Cache', 'start_byte': 0},
        'line': 5, 'start_byte': source.read_bytes().index(b'Cache()'), 'expression': 'Cache()',
    }] if relations else [])
    assert 'café' in result.document and '\\u00e9' not in result.document
    assert result.document.endswith('\n')
    assert result.document == generator.generate([str(source)])
    assert result.processed_file_count == 1
    assert result.total_size_bytes == source.stat().st_size
    assert result.partitions == []


# Request: Multiple files retain order, relative paths, and overlap deduplication.
def test_json_multiple_sources(tmp_path: Path):
    child = tmp_path / 'nested'
    child.mkdir()
    source = child / 'entry.py'
    source.write_text('def main(): pass\nif __name__ == "__main__": main()\n', encoding='utf-8')
    empty = tmp_path / 'empty.py'
    empty.write_text('value = 1\n', encoding='utf-8')

    result = create_generator(GeneratorConfig(format='json')).generate_with_report(
        [str(source), str(child), str(empty)],
    )
    entries = json.loads(result.document)['files']

    assert [entry['path'] for entry in entries] == ['nested/entry.py', 'empty.py']
    assert entries[0]['is_entry'] is True
    assert entries[0]['class_names'] == []
    assert [item['name'] for item in entries[0]['declarations']] == ['main']
    assert entries[1]['class_names'] == []
    assert entries[1]['declarations'] == []


# Request: JSON source parsing remains unsupported; empty results are valid JSON.
def test_json_empty_selection(tmp_path: Path):
    (tmp_path / 'data.json').write_text('{"value": 1}', encoding='utf-8')
    result = create_generator(GeneratorConfig(format='json')).generate_with_report([str(tmp_path)])
    assert json.loads(result.document) == {'schema_version': 2, 'files': [], 'relations': []}
    assert result.processed_file_count == 0


# Request: JSON uses detached extraction and skips relation association when there are no requested edges.
def test_json_avoids_optional_extraction(tmp_path: Path, monkeypatch):
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')

    def unexpected(*args, **kwargs):
        raise AssertionError('Optional diagram extraction or disabled relation resolution ran.')

    from tskel.extraction.ast_walker import AstWalker

    monkeypatch.setattr(AstWalker, 'walk_with_metadata', unexpected)
    monkeypatch.setattr(RelationResolver, 'resolve', unexpected)
    factory = create_generator(GeneratorConfig(format='json', enable_comment=False))
    direct = ContextGenerator([PythonHandler()], output_format='json')
    assert factory.generate([str(source)]) == direct.generate([str(source)])


# Request: Reject effective JSON segmentation before reading sources or writing files.
def test_json_rejects_segment_before_source_processing(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    generator = create_generator(GeneratorConfig(format='json'))
    with pytest.raises(ValueError, match='JSON output does not support segmented output'):
        generator.generate_with_report(['missing'], segment=1)
    with pytest.raises(SystemExit) as error:
        cli.main(['missing', '--format', 'json', '--segment', '1', '--file'])
    assert error.value.code == 1
    output = capsys.readouterr()
    assert output.out == ''
    assert 'JSON output does not support segmented output' in output.err
    assert list(tmp_path.iterdir()) == []


# Request: YAML-only segmentation retains display and quiet/stream behavior.
@pytest.mark.parametrize('quiet', [False, True])
def test_json_display_streams(tmp_path: Path, monkeypatch, capsys, quiet: bool):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / 'source.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')
    settings = tmp_path / 'tskel.yaml'
    settings.write_text('file: false\nsegment: 1\n', encoding='utf-8')
    args = ['source.py', '--format', 'json']
    if quiet:
        args.append('--quiet')
    expected = generate_from_args(args)
    cli.main(args)
    output = capsys.readouterr()
    assert json.loads(output.out) == json.loads(expected.document)
    assert output.out.endswith('\n\n') and not output.out.endswith('\n\n\n')
    assert output.err == '' if quiet else 'Format: json\nStyle: auto' in output.err
    assert set(tmp_path.iterdir()) == {source, settings}


# Request: Preserve tags, multiline find results, escaping, and configuration selection.
def test_json_preserves_find_rules_and_public_selection(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.ts').write_text('/* audit "café"\nsecond \\ line */\nclass Repo { private hidden() {} public run() {} }\n', encoding='utf-8')
    (tmp_path / 'skip.ts').write_text('class Skip {}', encoding='utf-8')
    (tmp_path / 'settings.yaml').write_text('format: json\npublic_only: true\nglobs: ["source.ts"]\nfind_rules:\n - id: audit\n   title: Audit\n   pattern: "audit[\\\\s\\\\S]*line"\n', encoding='utf-8')
    result = generate_from_args(['.', '--config', 'settings.yaml'])
    entries = json.loads(result.document)['files']
    assert [entry['path'] for entry in entries] == ['source.ts']
    rule, = entries[0]['find_results']
    assert (rule['id'], rule['title']) == ('audit', 'Audit')
    assert rule['matches'] == [{'line': 1, 'text': 'audit "café"\nsecond \\ line'}]
    repo, = entries[0]['declarations']
    assert [member['name'] for member in repo['members']] == ['run']


# Request: Quiet writes still save JSON while keeping both message streams empty.
def test_json_quiet_file_output(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')
    args = ['source.py', '--format', 'json', '--file', '--quiet']
    expected = generate_from_args(args)
    assert not (tmp_path / '.tskel.json').exists()
    cli.main(args)
    assert capsys.readouterr() == ('', '')
    assert (tmp_path / '.tskel.json').read_text(encoding='utf-8') == expected.document


# Request: String-only generation must not build an unused report.
def test_json_generate_skips_report(tmp_path: Path, monkeypatch):
    from tskel.output.report import ReportBuilder

    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')

    def unexpected(*args, **kwargs):
        raise AssertionError('generate() constructed a discarded report.')

    monkeypatch.setattr(ReportBuilder, 'build', unexpected)
    output = create_generator(GeneratorConfig(format='json')).generate([str(tmp_path)])
    assert json.loads(output)['files'][0]['class_names'] == ['Repo']


def test_json_v2_exposes_source_declarations(tmp_path: Path):
    source = tmp_path / 'repo.py'
    source.write_text(
        'class Repo:\n'
        '    def add(self, amount: int = 1) -> int: return amount\n'
        'def label(value: int) -> str: return str(value)\n',
        encoding='utf-8',
    )

    data = json.loads(generate_from_args([str(source), '--format', 'json']).document)

    assert data['schema_version'] == 2
    file, = data['files']
    assert 'outline' not in file
    repo, label = file['declarations']
    assert (repo['kind'], repo['qualified_name']) == ('class', 'Repo')
    add, = repo['members']
    assert add['qualified_name'] == 'Repo.add'
    assert add['return_type'] == 'int'
    receiver, amount = add['parameters']
    assert receiver['is_receiver'] is True
    assert (amount['name'], amount['type'], amount['default']) == ('amount', 'int', '1')
    assert (label['kind'], label['name'], label['return_type']) == ('function', 'label', 'str')



# Request: Retain tag locations even when line display and documentation are disabled.
def test_json_comment_tag_locations_are_independent_of_display(tmp_path: Path):
    source = tmp_path / 'source.py'
    source.write_text('# TODO: verify output\nclass Repo: pass\n', encoding='utf-8')
    config = tmp_path / 'settings.yaml'
    config.write_text('comment_tag: {enable: true, disable_lines: true}\n', encoding='utf-8')

    document = generate_from_args([str(source), '--config', str(config), '--format', 'json', '--comment', '0'])
    entry, = json.loads(document.document)['files']
    assert entry['comments'] == entry['declarations'][0]['comments'] == []
    assert entry['comment_tags'] == [{'tag': 'TODO', 'text': 'verify output', 'line': 1}]


# Request: Keep declared bases and resolve only unambiguous selected declarations.
def test_json_nested_inheritance_distinguishes_duplicate_names(tmp_path: Path):
    source = tmp_path / 'source.py'
    source.write_text(
        'class Base: pass\n'
        'class Outer:\n'
        '    class Base: pass\n'
        '    class Child(Base, Missing): pass\n',
        encoding='utf-8',
    )
    data = json.loads(generate_from_args([str(source), '--format', 'json']).document)
    file, = data['files']
    assert [item['qualified_name'] for item in file['declarations']] == [
        'Base', 'Outer', 'Outer.Base', 'Outer.Child',
    ]
    child = file['declarations'][-1]
    assert child['bases'] == ['Base', 'Missing']
    edge, = data['relations']
    assert edge['kind'] == 'inheritance'
    assert edge['source']['qualified_name'] == 'Outer.Child'
    assert edge['target']['qualified_name'] == 'Outer.Base'


# Request: Preserve cross-file endpoints and exact syntax for every selected call event.
def test_json_cross_file_calls_retain_source_events(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'repo.js').write_text('export class Repo { static get(value) {} }\n', encoding='utf-8')
    (tmp_path / 'client.js').write_text(
        'import {Repo} from "./repo.js";\nclass Client { run() { Repo.get(1); Repo.get(2); } }\n',
        encoding='utf-8',
    )
    config = tmp_path / 'settings.yaml'
    config.write_text('relation: {enable: true, include_import: false, class: {call_static: true}}\n',
                      encoding='utf-8')
    data = json.loads(generate_from_args(['.', '--config', str(config), '--format', 'json']).document)
    assert [edge['expression'] for edge in data['relations']] == ['Repo.get(1)', 'Repo.get(2)']
    for edge in data['relations']:
        assert edge['kind'] == 'call_static'
        assert edge['source']['qualified_name'] == 'Client.run'
        assert edge['target']['path'] == 'repo.js'
        assert edge['target']['qualified_name'] == 'Repo'


# Request: Emit explicit access and recognized Java member kinds.
def test_json_java_declaration_kinds_and_visibility(tmp_path: Path):
    source = tmp_path / 'Repo.java'
    source.write_text(
        'public class Repo { public static final int LIMIT = 3; private int value; }',
        encoding='utf-8',
    )
    file, = json.loads(generate_from_args([str(source), '--format', 'json']).document)['files']
    repo, = file['declarations']
    assert file['language'] == 'java'
    assert repo['visibility'] == 'public'
    assert [(item['kind'], item['visibility'], item['type']) for item in repo['members']] == [
        ('constant', 'public', 'int'), ('attribute', 'private', 'int'),
    ]



# Request: --json selects the JSON format and supports pretty and compact layouts.
@pytest.mark.parametrize('option', ['--json', '--json=pretty', '--json=compact'])
def test_json_shorthand_preserves_schema_and_selects_layout(tmp_path: Path, monkeypatch, capsys, option: str):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Caf\u00e9: pass\n', encoding='utf-8')
    expected = generate_from_args(['source.py', '--format=json']).document

    cli.main([option, 'source.py', '--quiet'])

    stdout, stderr = capsys.readouterr()
    assert stderr == ''
    assert json.loads(stdout) == json.loads(expected)
    assert 'Caf\u00e9' in stdout
    if option != '--json=pretty':
        assert stdout.rstrip('\n') == json.dumps(json.loads(expected), ensure_ascii=False, separators=(',', ':'))
    else:
        assert stdout == expected + '\n'



def test_json_compact_overrides_yaml_format_and_uses_default_filename(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')
    (tmp_path / 'tskel.yaml').write_text('format: mermaid\n', encoding='utf-8')

    cli.main(['source.py', '--json=compact', '--file', '--quiet'])

    saved = (tmp_path / '.tskel.json').read_text(encoding='utf-8')
    assert json.loads(saved)['schema_version'] == 2
    assert len(saved.splitlines()) == 1
    assert capsys.readouterr() == ('', '')


def test_last_format_option_controls_json_layout(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'source.py').write_text('class Repo: pass\n', encoding='utf-8')
    compact = generate_from_args(['source.py', '--format=mermaid', '--json=compact']).document
    pretty = generate_from_args(['source.py', '--json=compact', '--format=json']).document

    assert json.loads(compact) == json.loads(pretty)
    assert len(compact.splitlines()) == 1 < len(pretty.splitlines())


def test_json_rejects_unknown_layout(capsys):
    with pytest.raises(SystemExit) as error:
        cli.main(['--json=unknown'])
    assert error.value.code == 2
    assert '--json' in capsys.readouterr().err



def test_json_preserves_comments_and_original_source_excerpts(tmp_path: Path):
    source = tmp_path / 'repo.py'
    source.write_text(
        '"""File documentation."""\n'
        '# Class documentation.\n'
        'class Repo:\n'
        '    LIMIT: int = 3\n'
        '    def read(self,\n'
        '             value: str = "caf\u00e9") -> str:\n'
        '        """Method documentation."""\n'
        '        return value\n',
        encoding='utf-8', newline='\n',
    )
    args = [str(source), '--json']
    file, = json.loads(generate_from_args(args).document)['files']
    repo, = file['declarations']
    limit, read = repo['members']

    assert file['comments'] == ['File documentation.']
    assert repo['comments'] == ['Class documentation.']
    assert read['comments'] == ['Method documentation.']
    assert repo['source'] == 'class Repo:'
    assert limit['source'] == 'LIMIT: int = 3'
    assert read['source'] == 'def read(self,\n             value: str = "caf\u00e9") -> str:'
    raw = source.read_bytes()
    assert b'return value' in raw[read['span']['start_byte']:read['span']['end_byte']]

    disabled, = json.loads(generate_from_args([*args, '--comment', '0']).document)['files']
    disabled_repo, = disabled['declarations']
    assert disabled['comments'] == disabled_repo['comments'] == disabled_repo['members'][1]['comments'] == []
    assert disabled_repo['members'][1]['source'] == read['source']


def test_json_source_excerpts_exclude_filtered_typescript_method(tmp_path: Path):
    source = tmp_path / 'repo.ts'
    source.write_text(
        'export class Repo { private hidden() {} public read(): number { return 3; } }',
        encoding='utf-8',
    )
    args = [str(source), '--json', '--public-only']
    file, = json.loads(generate_from_args(args).document)['files']
    repo, = file['declarations']
    read, = repo['members']
    assert repo['source'] == 'class Repo'
    assert read['source'] == 'public read(): number'



@pytest.mark.parametrize(('filename', 'code', 'header'), [
    ('repo.go', 'package repo\ntype Repo struct { value int }\n', 'Repo struct'),
    ('repo.ex', 'def value(), do: 3\n', 'def value()'),
])
def test_json_source_excerpts_stop_at_language_specific_body(tmp_path: Path, filename: str, code: str, header: str):
    source = tmp_path / filename
    source.write_text(code, encoding='utf-8')
    file, = json.loads(generate_from_args([str(source), '--json']).document)['files']
    declaration, = file['declarations']
    assert declaration['source'] == header



def test_json_retains_text_exports_and_imports_outside_selection(tmp_path: Path):
    source = tmp_path / 'client.js'
    source.write_text('import {Repo as Store} from "./repo.js";\nexport class Client {}\n', encoding='utf-8')
    paths = [str(source)]
    settings = RelationConfigure(enable=True)
    text = create_generator(GeneratorConfig(relation=settings)).generate(paths)
    assert 'import {Repo as Store}' in text
    assert 'export class Client' in text

    document = create_generator(GeneratorConfig(format='json', relation=settings)).generate(paths)
    payload = json.loads(document)
    file, = payload['files']
    assert file['exports'] == [{
        'name': 'Client', 'binding': 'Client', 'module': None, 'line': 2,
        'start_byte': source.read_bytes().index(b'export'),
    }]
    relation, = payload['relations']
    assert relation['kind'] == 'import'
    assert relation['target']['path'] is None
    assert (relation['module'], relation['target_name'], relation['binding']) == ('./repo.js', 'Repo', 'Store')
    default = json.loads(generate_from_args([str(source), '--json']).document)
    assert default['files'][0]['exports'] == file['exports']
    assert default['relations'] == []


def test_json_retains_ruby_module_scope_visible_in_text(tmp_path: Path):
    source = tmp_path / 'repo.rb'
    source.write_text('module Service\n  def self.setup; end\n  class Repo; end\nend\n', encoding='utf-8')
    text = create_generator().generate([str(source)])
    assert 'module Service' in text and 'def self.setup' in text

    payload = json.loads(generate_from_args([str(source), '--json']).document)
    module, repo = payload['files'][0]['declarations']
    assert (module['kind'], module['qualified_name']) == ('module', 'Service')
    assert module['members'][0]['qualified_name'] == 'Service.setup'
    assert repo['qualified_name'] == 'Service.Repo'



def test_json_retains_parent_roles_from_native_text(tmp_path: Path):
    source = tmp_path / 'Repo.java'
    source.write_text('class Repo extends Base implements Readable, Writable {}', encoding='utf-8')
    text = create_generator().generate([str(source)])
    assert 'extends Base implements Readable, Writable' in text
    file, = json.loads(generate_from_args([str(source), '--json']).document)['files']
    repo, = file['declarations']
    assert repo['bases'] == ['Base', 'Readable', 'Writable']
    assert repo['interfaces'] == ['Readable', 'Writable']


def test_json_retains_unresolved_call_visible_in_text(tmp_path: Path):
    source = tmp_path / 'repo.py'
    source.write_text('def run(service: External):\n    service.save()\n', encoding='utf-8')
    settings = RelationConfigure(enable=True, class_kinds=frozenset({'call_instance'}))
    paths = [str(source)]
    assert 'call service.save' in create_generator(GeneratorConfig(relation=settings)).generate(paths)
    payload = json.loads(create_generator(GeneratorConfig(format='json', relation=settings)).generate(paths))
    call, = payload['relations']
    assert call['kind'] == 'call_instance'
    assert call['expression'] == 'service.save()'
    assert call['target_name'] == 'External'
    assert call['target']['path'] is None


def test_json_retains_global_scope_constant_comment_visible_in_text(tmp_path: Path):
    source = tmp_path / 'Repo.java'
    source.write_text('class Repo {\n    // Maximum size.\n    static final int LIMIT = 3;\n}\n', encoding='utf-8')
    args = [str(source), '--comment_scope', 'global']
    assert 'Maximum size.' in generate_from_args(args).document
    file, = json.loads(generate_from_args([*args, '--json']).document)['files']
    limit, = file['declarations'][0]['members']
    assert limit['comments'] == ['Maximum size.']



# Request: Control JSON detail with three tiers across levels 1 to 5.
@pytest.mark.parametrize(('level', 'tier'), [(1, 'summary'), (2, 'summary'), (3, 'structure'), (4, 'structure'), (5, 'full')])
def test_json_level_selects_information_tier(tmp_path: Path, level: int, tier: str):
    source = tmp_path / 'repo.py'
    source.write_text(
        'class Repo:\n    """A repository."""\n    def read(self, limit: int = 3) -> str: pass\n',
        encoding='utf-8',
    )
    args = [str(source), '--json']
    payload = json.loads(generate_from_args([*args, '--json_level', str(level)]).document)
    assert payload['schema_version'] == 2
    file, = payload['files']
    assert file['class_names'] == ['Repo']
    repo, = file['declarations']
    if tier == 'summary':
        assert repo == {'kind': 'class', 'name': 'Repo', 'qualified_name': 'Repo'}
    else:
        read, = repo['members']
        assert read['return_type'] == 'str'
        assert read['parameters'][1]['default'] == '3'
        assert ('source' in read['parameters'][1]) == (tier == 'full')
    if tier == 'full':
        assert payload == json.loads(generate_from_args(args).document)
        assert repo['comments'] == ['A repository.']
        assert repo['source'] == 'class Repo:'
        assert 'span' in repo
    else:
        assert 'relations' not in payload
        assert 'find_results' not in file
        assert 'comments' not in repo
        assert 'source' not in repo


# Request: Support JSON configuration and honor explicit CLI overrides.
def test_json_config_sets_level_with_cli_precedence(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'repo.py').write_text('class Repo: pass\n', encoding='utf-8')
    (tmp_path / 'settings.json').write_text(
        '{"paths":["repo.py"],"format":"json","json_level":1}', encoding='utf-8',
    )
    args = ['--config', 'settings.json']
    summary = json.loads(generate_from_args(args).document)
    complete = json.loads(generate_from_args([*args, '--json-level=5']).document)
    assert 'members' not in summary['files'][0]['declarations'][0]
    assert complete['files'][0]['declarations'][0]['members'] == []


@pytest.mark.parametrize('value', [0, 6, '3', True])
def test_json_config_rejects_invalid_levels(tmp_path: Path, value: int | str):
    config = tmp_path / 'settings.json'
    config.write_text(json.dumps({'format': 'json', 'json_level': value}), encoding='utf-8')
    with pytest.raises(ValueError, match='json_level must be an integer from 1 to 5'):
        generate_from_args(['--config', str(config)])
