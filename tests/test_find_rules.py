"""Exercise find-rule configuration, execution, and published examples."""

from dataclasses import replace
from pathlib import Path
import re
from textwrap import indent

import pytest

from tskel.configuration import CliOverrides, ConfigurationError, ConfigurationLoader, GeneratorConfig
from tskel import PythonHandler, SourceAnalyzer, create_handler, generate_from_args, parse_source
from tskel.extraction.find_rules import CommentTagExtractor, FindRule, FindRuleExtractor, FindTarget
from tskel.language_parser.source_nodes import SourceLineReader, SourceNodeKind, SourceNodeSearch


def _load_config(tmp_path: Path, rules: str) -> GeneratorConfig:
    """Load rule YAML from an explicit temporary configuration file."""
    config_path = tmp_path / 'rules.yaml'
    config_path.write_text('file: false\nfind_rules:\n' + indent(rules, '  '), encoding='utf-8')
    return ConfigurationLoader().load(CliOverrides(config=str(config_path)))


# Request: Temporarily disable a rule -> retain its definition without running it.
def test_configuration_retains_disabled_rule(tmp_path: Path):
    config_path = tmp_path / 'rules.yaml'
    config_path.write_text(
        'find_rules:\n'
        '  - id: audit\n'
        '    title: Audit\n'
        '    pattern: audit\n'
        '    enabled: false\n',
        encoding='utf-8',
    )

    config = ConfigurationLoader().load(CliOverrides(config=str(config_path)))

    assert len(config.find_rules) == 1
    assert config.find_rules[0].enabled is False


# Request: Temporarily disable a rule -> omit it from execution results.
def test_disabled_rule_is_excluded_from_results():
    handler = PythonHandler()
    extractor = FindRuleExtractor((
        FindRule('disabled', 'Disabled', re.compile('audit'), enabled=False),
        FindRule('active', 'Active', re.compile('audit')),
    ))
    analyzer = SourceAnalyzer(handler, find_rule_extractor=extractor)

    result = analyzer.analyze(parse_source(b'# audit\n', handler))

    assert [rule.id for rule in result.find_results] == ['active']
    assert [match.text for match in result.find_results[0].matches] == ['audit']


# Request: Rule disabling is optional -> existing definitions stay enabled.
@pytest.mark.parametrize('setting', ['', '  enabled: true\n'])
def test_rule_is_enabled_by_default(tmp_path: Path, setting: str):
    config = _load_config(tmp_path, '- id: audit\n  title: Audit\n  pattern: audit\n' + setting)

    assert config.find_rules[0].enabled is True


# Request: Keep strict configuration validation -> enabled must be a YAML boolean.
@pytest.mark.parametrize('value', ['"false"', '"true"', '0', '1', 'null', '[]', '{}'])
def test_enabled_rejects_non_boolean_values(tmp_path: Path, value: str):
    with pytest.raises(ConfigurationError, match=r'\.enabled.*must be a boolean'):
        _load_config(tmp_path, f'- id: audit\n  title: Audit\n  pattern: audit\n  enabled: {value}\n')


# Request: Disabling controls execution only -> invalid definitions still fail validation.
@pytest.mark.parametrize(('fields', 'message'), [
    ('id: audit\n  title: Audit\n  pattern: "["', 'invalid regex'),
    ('id: audit\n  title: Audit\n  pattern: audit\n  target: code', 'target must be'),
    ('id: audit\n  pattern: audit', 'title'),
    ('id: audit\n  title: Audit', 'pattern'),
    ('id: " "\n  title: Audit\n  pattern: audit', 'non-blank'),
    ('id: audit\n  title: " "\n  pattern: audit', 'non-blank'),
    ('id: audit\n  title: Audit\n  pattern: audit\n  unknown: true', 'unknown fields'),
])
def test_disabled_rule_is_still_validated(tmp_path: Path, fields: str, message: str):
    with pytest.raises(ConfigurationError, match=message):
        _load_config(tmp_path, '- ' + fields + '\n  enabled: false\n')


# Request: Retain disabled definitions -> their IDs must still be unique.
def test_disabled_rule_id_cannot_duplicate_enabled_rule(tmp_path: Path):
    with pytest.raises(ConfigurationError, match='Duplicate find rule id'):
        _load_config(tmp_path,
            '- id: audit\n  title: Audit\n  pattern: audit\n'
            '- id: audit\n  title: Hidden\n  pattern: audit\n  enabled: false\n')


# Request: Preserve active rule order -> disabled rules do not shift match storage.
def test_disabled_rules_do_not_change_active_order():
    handler = PythonHandler()
    rules = tuple(
        FindRule(name, name, re.compile('audit'), enabled=enabled)
        for name, enabled in [('before', False), ('first', True), ('between', False),
                              ('second', True), ('after', False)]
    )
    analyzer = SourceAnalyzer(handler, find_rule_extractor=FindRuleExtractor(rules))

    result = analyzer.analyze(parse_source(b'# audit\n', handler))

    assert [rule.id for rule in result.find_results] == ['first', 'second']
    assert all([match.text for match in rule.matches] == ['audit'] for rule in result.find_results)


# Request: Disabled rules do not affect syntax errors -> only active targets matter.
@pytest.mark.parametrize('target', [FindTarget.COMMENT, FindTarget.NON_COMMENT])
def test_disabled_classified_rule_allows_erroneous_source(target: FindTarget):
    handler = PythonHandler()
    extractor = FindRuleExtractor((
        FindRule('disabled', 'Disabled', re.compile('audit'), target, enabled=False),
        FindRule('active', 'Active', re.compile('audit')),
    ))
    analyzer = SourceAnalyzer(handler, find_rule_extractor=extractor)
    parsed = parse_source(b'class Broken(:\n    # audit\n', handler)
    assert parsed.tree.root_node.has_error

    result = analyzer.analyze(parsed)

    assert [rule.id for rule in result.find_results] == ['active']
    assert result.find_results[0].matches[0].text == 'audit'


# Request: Keep current regression coverage -> active classified rules still reject errors.
@pytest.mark.parametrize('target', [FindTarget.COMMENT, FindTarget.NON_COMMENT])
def test_enabled_classified_rule_rejects_erroneous_source(target: FindTarget):
    handler = PythonHandler()
    extractor = FindRuleExtractor((FindRule('audit', 'Audit', re.compile('audit'), target),))
    analyzer = SourceAnalyzer(handler, find_rule_extractor=extractor)

    with pytest.raises(ValueError, match='Cannot classify comment nodes'):
        analyzer.analyze(parse_source(b'class Broken(:\n    # audit\n', handler))


# Request: Disable all rules -> the searcher is inactive while tags remain independent.
@pytest.mark.parametrize('tags', [False, True])
def test_all_disabled_rules_preserve_comment_tag_setting(tags: bool):
    handler = PythonHandler()
    extractor = FindRuleExtractor((FindRule('audit', 'Audit', re.compile('TODO'), enabled=False),))
    analyzer = SourceAnalyzer(handler, find_rule_extractor=extractor,
                              annotator=CommentTagExtractor(enabled=tags))

    result = analyzer.analyze(parse_source(b'# TODO: review\n', handler))

    assert extractor.enabled is False
    assert result.find_results == []
    assert result.comment_tags == (['L1 - TODO: review'] if tags else [])


# Request: Disable all rules -> skip node classification when tags are also disabled.
def test_all_disabled_rules_skip_node_classification(monkeypatch: pytest.MonkeyPatch):
    handler = PythonHandler()
    extractor = FindRuleExtractor((FindRule('audit', 'Audit', re.compile('audit'), enabled=False),))
    search = SourceNodeSearch(handler, (extractor, CommentTagExtractor(enabled=False)))
    parsed = parse_source(b'# audit\n', handler)
    monkeypatch.setattr(search, '_classify_sources',
                        lambda root: pytest.fail('Disabled searches must skip node classification'))

    search.search(parsed.tree.root_node, SourceLineReader(parsed.source), False)

    assert extractor.get_results() == []


# Request: Disabled definitions are not executed -> no node decoding or regex matching.
def test_disabled_rules_do_not_read_node_text(monkeypatch: pytest.MonkeyPatch):
    handler = PythonHandler()
    parsed = parse_source(b'value = "audit"\n', handler)
    extractor = FindRuleExtractor((FindRule('audit', 'Audit', re.compile('audit'), enabled=False),))
    reader = SourceLineReader(parsed.source)
    monkeypatch.setattr(reader, 'read', lambda node: pytest.fail('Disabled rules must not read source nodes'))

    extractor.search_node(parsed.tree.root_node.children[0], SourceNodeKind.NON_COMMENT, reader)

    assert extractor.get_results() == []


# Request: Keep a simple reusable extractor -> matches reset between files.
def test_mixed_rules_reset_matches_between_sources():
    handler = PythonHandler()
    extractor = FindRuleExtractor((
        FindRule('disabled', 'Disabled', re.compile('audit'), enabled=False),
        FindRule('active', 'Active', re.compile('audit')),
    ))
    analyzer = SourceAnalyzer(handler, find_rule_extractor=extractor)

    first = analyzer.analyze(parse_source(b'# audit\n', handler), 'first.py')
    second = analyzer.analyze(parse_source(b'value = 1\n', handler), 'second.py')

    assert first.find_results[0].matches[0].text == 'audit'
    assert [rule.id for rule in second.find_results] == ['active']
    assert second.find_results[0].matches == ()


# Request: Preserve Python consumers -> the added field does not change positional meanings.
def test_existing_positional_rule_arguments_keep_their_meanings():
    rule = FindRule('audit', 'Audit', re.compile('audit'), FindTarget.COMMENT, True, True)

    assert rule.enabled is True
    assert rule.target is FindTarget.COMMENT
    assert rule.disable_lines is True
    assert rule.whole_line is True


# Request: Disable rules through CLI/YAML -> disabled sections do not reach output.
def test_generation_omits_disabled_sections(tmp_path: Path):
    _load_config(tmp_path,
        '- id: hidden\n  title: Hidden audit\n  pattern: audit\n  enabled: false\n'
        '- id: visible\n  title: Visible audit\n  pattern: audit\n')
    source_path = tmp_path / 'source.py'
    source_path.write_text('# audit\n', encoding='utf-8')

    result = generate_from_args([str(source_path), '--config', str(tmp_path / 'rules.yaml')])

    assert '### Visible audit' in result.document
    assert '### Hidden audit' not in result.document


# Request: Provide reliable samples -> all supplied inputs must parse successfully.
@pytest.mark.parametrize('filename', ['sample.py', 'sample.js'])
def test_example_source_has_valid_syntax(filename: str):
    example_dir = Path(__file__).resolve().parents[1] / 'examples' / 'find_rules'
    parsed = parse_source((example_dir / filename).read_bytes(), create_handler(Path(filename).suffix))

    assert not parsed.tree.root_node.has_error


# Request: Publish useful examples -> verify both language examples and all-disabled output.
@pytest.mark.parametrize('settings', ['settings.yaml', 'all_disabled.yaml'])
def test_published_example_generation(settings: str):
    example_dir = Path(__file__).resolve().parents[1] / 'examples' / 'find_rules'
    result = generate_from_args([
        str(example_dir / 'sample.py'), str(example_dir / 'sample.js'),
        '--config', str(example_dir / settings), '--comment', 'false',
    ])

    assert result.processed_file_count == 2
    assert '### String Markers' not in result.document
    assert '### Comment Tags' not in result.document
    if settings == 'all_disabled.yaml':
        assert '### Audit Markers' not in result.document
        assert '### Debug Calls' not in result.document
        return
    assert result.document.count('### Audit Markers') == 2
    assert result.document.count('### Debug Calls') == 2
    assert 'L1 - @audit: document greeting behavior.' in result.document
    assert 'L10 -     print(f"Hello, {name}!")' in result.document
    assert 'L9 -     console.log(`Hello, ${name}!`);' in result.document
    assert '### Shared Tokens\n\nSHARED_TOKEN\nSHARED_TOKEN' in result.document
    assert 'L1 -\n@audit: review greeting output.\n * Confirm the greeting before release.' in result.document


# Request: Document toggling a disabled rule -> enabling it exposes its matches.
def test_enabling_example_string_rule_adds_results():
    example_dir = Path(__file__).resolve().parents[1] / 'examples' / 'find_rules'
    config = ConfigurationLoader().load(CliOverrides(config=str(example_dir / 'settings.yaml')))
    rules = tuple(replace(rule, enabled=True) if rule.id == 'string_markers' else rule
                  for rule in config.find_rules)
    handler = PythonHandler()
    analyzer = SourceAnalyzer(handler, find_rule_extractor=FindRuleExtractor(rules))

    result = analyzer.analyze(parse_source((example_dir / 'sample.py').read_bytes(), handler))

    string_result = next(rule for rule in result.find_results if rule.id == 'string_markers')
    assert [(match.line_number, match.text) for match in string_result.matches] == [(5, 'literal_marker')]
