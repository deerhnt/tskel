"""Verify glob selection through the public CLI-option and discovery boundaries."""

from pathlib import Path
import argparse
import os
import re
from unittest.mock import patch

import pytest
import yaml

from tskel import ContextGenerator, GeneratorConfig, PythonHandler, create_generator, generate_from_args
from tskel.arguments import parse_configuration
from tskel.configuration import CliOverrides, ConfigurationError, ConfigurationLoader
from tskel.file_processor import FileCollector, GitIgnoreMatcher, SourcePathFilter
from tskel.language_handlers import JavaScriptHandler


def _source(root: Path, relative_path: str, name: str = 'Selected') -> Path:
    """Create a source fixture without executing its declarations."""
    path = root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    source = f'class {name} {{}}\n' if path.suffix == '.js' else f'class {name}: pass\n'
    path.write_text(source, encoding='utf-8')
    return path


# Request: Add --glob alongside --filter -> both groups must accept a selected file.
def test_argument_generation_applies_glob_before_regex(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _source(tmp_path, 'root.py', 'Root')
    _source(tmp_path, 'nested/selected.py')
    _source(tmp_path, 'nested/other.js', 'Other')
    result = generate_from_args(['.', '--glob', '*.py', '--filter', '^nested/'])
    assert result.processed_file_count == 1
    assert result.class_names == ['Selected']
    assert 'nested/selected.py' in result.document.replace('\\', '/')
    assert capsys.readouterr() == ('', '')


@pytest.mark.parametrize(('pattern', 'path', 'accepted'), [
    ('*.py', 'repo.py', True),
    ('*.py', 'src/deep/repo.py', True),
    ('src/*.py', 'src/repo.py', True),
    ('src/*.py', 'src/deep/repo.py', True),
    ('src/*.py', 'lib/src/repo.py', False),
    ('*.py', 'package.py/repo.js', False),
    ('**/*.py', 'repo.py', False),
    ('**/*.py', 'src/repo.py', True),
    ('src/**/*.py', 'src/repo.py', False),
    ('src/**/*.py', 'src/deep/repo.py', True),
    ('*.py', 'Repo.PY', False),
    ('?.py', 'a.py', True),
    ('?.py', 'aa.py', False),
    ('[ab].py', 'b.py', True),
    ('[!ab].py', 'c.py', True),
    ('[!ab].py', 'a.py', False),
    ('space name.py', 'space name.py', True),
    ('!*.py', '!repo.py', True),
    ('!*.py', 'repo.py', False),
    ('{a,b}.py', 'a.py', False),
])
def test_globs_use_case_sensitive_whole_path_wildcards(pattern, path, accepted):
    selection = SourcePathFilter(globs=[pattern], disable_excludes_default=True)
    assert selection.is_relative_path_allowed(path) is accepted


@pytest.mark.parametrize(('path', 'accepted'), [
    ('src/selected.py', True), ('src/selected.js', True),
    ('src/other.py', False), ('lib/selected.py', False), ('src/selected.java', False),
])
def test_glob_and_regex_groups_intersect(path, accepted):
    selection = SourcePathFilter(globs=['*.py', '*.js'], filters=['^src/selected', '^other/'])
    assert selection.is_relative_path_allowed(path) is accepted


@pytest.mark.parametrize(('filters', 'path', 'accepted'), [
    ([], 'build/generated.py', False),
    ([], 'generated.py', False),
    (['generated'], 'build/generated.py', True),
    (['generated'], 'build/generated.js', False),
    ([], 'src/visible.py', True),
])
def test_globs_preserve_regex_exclusion_precedence(filters, path, accepted):
    selection = SourcePathFilter(globs=['*.py'], filters=filters, excludes=['generated'])
    assert selection.is_relative_path_allowed(path) is accepted


def test_glob_failure_short_circuits_regex(monkeypatch):
    selection = SourcePathFilter(globs=['*.py'], filters=['selected'])

    def unexpected_regex(*args):
        pytest.fail('A glob-rejected candidate must not reach regex matching.')

    monkeypatch.setattr(selection, '_matches_any', unexpected_regex)
    assert selection.is_relative_path_allowed('selected.js') is False


def test_glob_failure_short_circuits_file_gitignore(tmp_path, monkeypatch):
    _source(tmp_path, 'visible.py')
    _source(tmp_path, 'rejected.js')
    calls = []
    original = GitIgnoreMatcher.is_ignored

    def record(matcher, path, is_directory=False):
        calls.append(Path(path).name)
        return original(matcher, path, is_directory)

    monkeypatch.setattr(GitIgnoreMatcher, 'is_ignored', record)
    files = FileCollector([PythonHandler(), JavaScriptHandler()], globs=['*.py']).collect([str(tmp_path)])
    assert [Path(path).name for path in files] == ['visible.py']
    assert calls == ['visible.py']


@pytest.mark.parametrize('filters', [[], ['.*']])
@pytest.mark.parametrize('disabled', [False, True])
def test_globs_preserve_root_and_nested_gitignore(tmp_path, filters, disabled):
    names = ['visible.py', 'ignored.py', 'ignored_dir/inside.py', 'nested/local.py', 'nested/kept.py']
    for name in names:
        _source(tmp_path, name)
    (tmp_path / '.gitignore').write_text('ignored.py\nignored_dir/\nnested/*.py\n', encoding='utf-8')
    (tmp_path / 'nested/.gitignore').write_text('!kept.py\n', encoding='utf-8')
    files = FileCollector([PythonHandler()], globs=['*.py'], filters=filters,
                          disable_gitignore=disabled).collect([str(tmp_path)])
    expected = set(names) if disabled else {'visible.py', 'nested/kept.py'}
    assert {Path(path).relative_to(tmp_path).as_posix() for path in files} == expected


@pytest.mark.parametrize('pattern', ['*.py', '*.js'])
def test_explicit_files_keep_gitignore_bypass_and_glob_selection(tmp_path, pattern):
    path = _source(tmp_path, 'ignored.py')
    (tmp_path / '.gitignore').write_text('ignored.py\n', encoding='utf-8')
    files = FileCollector([PythonHandler()], globs=[pattern]).collect([str(path)])
    assert files == ([str(path)] if pattern == '*.py' else [])


def test_glob_paths_are_local_to_each_input_and_results_are_deduplicated(tmp_path):
    first = _source(tmp_path, 'first/nested/item.py', 'First')
    second = _source(tmp_path, 'second/nested/item.py', 'Second')
    roots = [str(tmp_path / 'first'), str(tmp_path / 'second'), str(first)]
    files = FileCollector([PythonHandler()], globs=['nested/*.py', 'item.py']).collect(roots)
    assert files == [str(first), str(second)]


def test_filename_globs_do_not_prune_parent_directories(tmp_path):
    path = _source(tmp_path, 'deep/nested/selected.py')
    _source(tmp_path, 'build/generated.py')
    files = FileCollector([PythonHandler()], globs=['*.py']).collect([str(tmp_path)])
    assert files == [str(path)]


def test_no_pattern_and_directory_fast_paths_remain_valid():
    selection = SourcePathFilter(disable_excludes_default=True)
    assert not selection.requires_relative_path
    assert selection.is_relative_path_allowed('anything')
    assert selection.is_relative_path_allowed('directory', is_directory=True)
    with_glob = SourcePathFilter(globs=['*.py'], disable_excludes_default=True)
    assert with_glob.requires_relative_path
    assert with_glob.is_relative_path_allowed('directory', is_directory=True)


def test_invalid_regex_is_not_hidden_by_a_glob():
    with pytest.raises(re.error):
        SourcePathFilter(globs=['nothing'], filters=['['])


def test_cli_globs_append_to_yaml_without_mutating_overrides(tmp_path):
    config_path = tmp_path / 'settings.yaml'
    config_path.write_text('globs: ["*.py"]\nfilters: ["^src/"]\n', encoding='utf-8')
    values = ['*.js']
    config = ConfigurationLoader().load(CliOverrides(config=str(config_path), globs=values))
    assert config.globs == ['*.py', '*.js']
    assert config.filters == ['^src/']
    assert values == ['*.js']
    values.append('*.ts')
    assert config.globs == ['*.py', '*.js']


@pytest.mark.parametrize('value', [None, '*.py', True, 1, [''], [None], [1]])
def test_yaml_rejects_invalid_globs(tmp_path, value):
    path = tmp_path / 'invalid.yaml'
    path.write_text(yaml.safe_dump({'globs': value}), encoding='utf-8')
    with pytest.raises(ConfigurationError, match='globs'):
        ConfigurationLoader().load(CliOverrides(config=str(path)))


@pytest.mark.parametrize('value', ['*.py', [''], [None], [1]])
def test_python_overrides_reject_invalid_globs(tmp_path, value):
    with pytest.raises(ConfigurationError, match='globs'):
        ConfigurationLoader().load(CliOverrides(globs=value), cwd=str(tmp_path))


def test_cli_validates_empty_globs_and_preserves_pattern_spaces(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigurationError, match='globs'):
        parse_configuration(['--glob', ''])
    config = parse_configuration(['--glob', 'space name.py', '--glob', '*.py'])
    assert config.globs == ['space name.py', '*.py']


@pytest.mark.parametrize('output_format', ['text', 'json', 'plantuml', 'mermaid'])
def test_configured_and_direct_generators_use_globs(tmp_path, output_format):
    _source(tmp_path, 'chosen.py', 'Chosen')
    _source(tmp_path, 'other.py', 'Other')
    configured = create_generator(GeneratorConfig(globs=['chosen.py'], format=output_format))
    direct = ContextGenerator([PythonHandler()], globs=['chosen.py'], output_format=output_format)
    for generator in (configured, direct):
        result = generator.generate_with_report([str(tmp_path)])
        assert result.processed_file_count == 1
        assert result.class_names == ['Chosen']
        assert 'Other' not in result.document


def test_injected_selection_collaborators_remain_authoritative(tmp_path):
    path = _source(tmp_path, 'chosen.py')
    policy = SourcePathFilter(globs=['*.py'])
    collector = FileCollector([PythonHandler()], path_filter=policy, globs=['*.js'])
    generator = ContextGenerator([PythonHandler()], collector=collector, globs=['*.ts'])
    assert collector.collect([str(path)]) == [str(path)]
    assert generator.generate_with_report([str(path)]).class_names == ['Selected']


def test_globs_reuse_one_relative_prefix_per_walk_directory(tmp_path):
    for name in ['first.py', 'second.py', 'nested/third.py']:
        _source(tmp_path, name)
    collector = FileCollector([PythonHandler()], globs=['*.py'], disable_gitignore=True,
                              disable_excludes_default=True)
    with patch('tskel.file_processor.os.path.relpath', wraps=os.path.relpath) as relative_path:
        assert len(collector.collect([str(tmp_path)])) == 3
    assert relative_path.call_count == 1


def test_empty_globs_preserve_existing_generation(tmp_path):
    _source(tmp_path, 'visible.py')
    _source(tmp_path, 'build/hidden.py', 'Hidden')
    default = create_generator().generate_with_report([str(tmp_path)])
    explicit = create_generator(GeneratorConfig(globs=[])).generate_with_report([str(tmp_path)])
    assert explicit == default


def test_argument_generation_merges_yaml_and_cli_globs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _source(tmp_path, 'nested/selected.py')
    _source(tmp_path, 'nested/other.js', 'Other')
    _source(tmp_path, 'root.py', 'Root')
    (tmp_path / 'tskel.yaml').write_text('globs: ["*.js"]\nfilters: ["^nested/"]\n', encoding='utf-8')
    result = generate_from_args(['.', '--glob', '*.py'])
    assert result.processed_file_count == 2
    assert set(result.class_names) == {'Selected', 'Other'}


def test_missing_glob_argument_keeps_library_errors_silent(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(argparse.ArgumentError):
        parse_configuration(['--glob'])
    assert capsys.readouterr() == ('', '')
    assert list(tmp_path.iterdir()) == []


def test_glob_does_not_change_suffix_or_selected_language_dispatch(tmp_path):
    _source(tmp_path, 'ignored.txt')
    alias = _source(tmp_path, 'alias.py3', 'Alias')
    _source(tmp_path, 'forced.js', 'Forced')
    collector = FileCollector([PythonHandler()], globs=['*'])
    assert collector.collect([str(tmp_path)]) == [str(alias)]
    generator = ContextGenerator([PythonHandler()], selected_lang='py', globs=['*.txt'])
    assert generator.generate_with_report([str(tmp_path / 'ignored.txt')]).class_names == []
    (tmp_path / 'forced.js').write_text('class Forced: pass\n', encoding='utf-8')
    generator = ContextGenerator([PythonHandler(), JavaScriptHandler()], selected_lang='py', globs=['*.js'])
    assert generator.generate_with_report([str(tmp_path / 'forced.js')]).class_names == ['Forced']


def test_missing_inputs_are_not_hidden_by_globs(tmp_path):
    with pytest.raises(ValueError, match='not found'):
        FileCollector([PythonHandler()], globs=['nothing']).collect([str(tmp_path / 'missing.py')])
