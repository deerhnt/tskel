import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
import yaml

from tskel.comment_types import CommentType
from tskel.configuration import CliOverrides, ConfigurationError, ConfigurationLoader, Segment


class TestFindRuleConfiguration(unittest.TestCase):
    def test_rejects_unknown_top_level_settings(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            config_path.write_text(yaml.safe_dump({'unknown_setting': True}), encoding='utf-8')
            with self.assertRaisesRegex(ConfigurationError, 'Unsupported configuration key'):
                ConfigurationLoader().load(CliOverrides(config=str(config_path)))

    def test_loads_paths_from_yaml(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            config_path.write_text(yaml.safe_dump({'paths': ['dir1', 'dir2']}), encoding='utf-8')
            config = ConfigurationLoader().load(CliOverrides(config=str(config_path)))

        self.assertEqual(config.paths, ['dir1', 'dir2'])

    def test_defaults_paths_to_current_directory(self):
        with TemporaryDirectory() as temp_dir:
            config = ConfigurationLoader().load(CliOverrides(), cwd=temp_dir)

        self.assertEqual(config.paths, ['./'])

    def test_cli_paths_replace_yaml_paths(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            config_path.write_text(yaml.safe_dump({'paths': ['dir1']}), encoding='utf-8')
            config = ConfigurationLoader().load(
                CliOverrides(config=str(config_path), paths=['dir2', 'dir3'])
            )

        self.assertEqual(config.paths, ['dir2', 'dir3'])

    def test_rejects_invalid_paths(self):
        for paths in ([], 'dir1', None, [1], [''], ['   ']):
            with self.subTest(paths=paths), TemporaryDirectory() as temp_dir:
                config_path = Path(temp_dir) / 'config.yaml'
                config_path.write_text(yaml.safe_dump({'paths': paths}), encoding='utf-8')
                with self.assertRaisesRegex(ConfigurationError, 'paths'):
                    ConfigurationLoader().load(CliOverrides(config=str(config_path)))

    def test_loads_find_rules_from_explicit_config(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'rules.yaml'
            config_path.write_text(yaml.safe_dump({'find_rules': [
                {'id': 'audit', 'title': 'Audit', 'pattern': '@audit'},
                {'id': 'legacy', 'title': 'Legacy', 'pattern': 'legacy'},
            ]}), encoding='utf-8')

            config = ConfigurationLoader().load(CliOverrides(config=str(config_path)))

        self.assertEqual([rule.id for rule in config.find_rules], ['audit', 'legacy'])

    def test_rejects_invalid_find_rule_yaml(self):
        valid_rule = {'id': 'audit', 'title': 'Audit', 'pattern': '@audit'}
        invalid_cases = [
            (None, 'must be a list'),
            ([dict(valid_rule, pattern='[')], 'invalid regex'),
            ([dict(valid_rule, target='code')], 'target must be'),
            ([valid_rule, valid_rule], 'Duplicate find rule id'),
            ([{'name': 'audit', 'title': 'Audit', 'pattern': '@audit'}], 'unknown fields'),
            ([dict(valid_rule, extra=True)], 'unknown fields'),
            ([dict(valid_rule, disable_lines='false')], 'disable_lines'),
        ]

        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'rules.yaml'
            for rules, message in invalid_cases:
                with self.subTest(rules=rules):
                    config_path.write_text(
                        yaml.safe_dump({'find_rules': rules}), encoding='utf-8'
                    )
                    with self.assertRaisesRegex(ConfigurationError, message):
                        ConfigurationLoader().load(CliOverrides(config=str(config_path)))

    def test_defaults_enable_documentation_and_tag_output(self):
        with TemporaryDirectory() as temp_dir:
            config = ConfigurationLoader().load(CliOverrides(), cwd=temp_dir)

        self.assertTrue(config.enable_comment)
        self.assertIs(type(config.comment_scope), set)
        self.assertEqual(config.comment_scope, {CommentType.ALL})
        self.assertTrue(config.comment_tag_lines)
        self.assertFalse(config.comment_tag_disable_lines)

    def test_loads_nested_comment_settings(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            config_path.write_text(yaml.safe_dump({
                'comment': {'enable': False, 'scope': ['class']},
                'comment_tag': {'enable': True, 'disable_lines': True},
            }), encoding='utf-8')
            config = ConfigurationLoader().load(CliOverrides(config=str(config_path)))

        self.assertFalse(config.enable_comment)
        self.assertEqual(config.comment_scope, {CommentType.CLASS})
        self.assertTrue(config.comment_tag_lines)
        self.assertTrue(config.comment_tag_disable_lines)

    def test_rejects_unknown_nested_comment_settings(self):
        for settings in ({'enabled': False}, {'scope': ['all'], 'extra': True}):
            with self.subTest(settings=settings), TemporaryDirectory() as temp_dir:
                config_path = Path(temp_dir) / 'config.yaml'
                config_path.write_text(yaml.safe_dump({'comment': settings}), encoding='utf-8')
                with self.assertRaises(ConfigurationError):
                    ConfigurationLoader().load(CliOverrides(config=str(config_path)))


@pytest.mark.parametrize('setting', ['public_only', 'disable_excludes_default'])
def test_boolean_setting_defaults_to_false(tmp_path, setting):
    config = ConfigurationLoader().load(CliOverrides(), cwd=str(tmp_path))
    assert getattr(config, setting) is False


@pytest.mark.parametrize('setting', ['public_only', 'disable_excludes_default'])
def test_boolean_setting_loads_true_from_yaml(tmp_path, setting):
    config_path = tmp_path / 'config.yaml'
    config_path.write_text(yaml.safe_dump({setting: True}), encoding='utf-8')

    config = ConfigurationLoader().load(CliOverrides(config=str(config_path)))

    assert getattr(config, setting) is True


@pytest.mark.parametrize('setting', ['public_only', 'disable_excludes_default'])
def test_boolean_setting_rejects_non_boolean_value(tmp_path, setting):
    config_path = tmp_path / 'config.yaml'
    config_path.write_text(yaml.safe_dump({setting: 'true'}), encoding='utf-8')

    with pytest.raises(ConfigurationError, match='must be a boolean'):
        ConfigurationLoader().load(CliOverrides(config=str(config_path)))


class TestSegmentConfiguration(unittest.TestCase):
    def test_loads_segment_settings_from_yaml(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            config_path.write_text(
                yaml.safe_dump({'segment': 2, 'segment_dir': 'generated'}),
                encoding='utf-8',
            )

            config = ConfigurationLoader().load(
                CliOverrides(config=str(config_path))
            )

        self.assertIs(config.segment, Segment.DEPTH_2)
        self.assertEqual(config.segment_dir, 'generated')

    def test_defaults_segment_and_output_directory(self):
        with TemporaryDirectory() as temp_dir:
            config = ConfigurationLoader().load(CliOverrides(), cwd=temp_dir)

        self.assertIs(config.segment, Segment.NONE)
        self.assertEqual(config.segment_dir, '.tskel')

    def test_rejects_invalid_segment_values(self):
        invalid_values = [-1, Segment.FILE.value, 1.5, '2', 'file', True]
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            for value in invalid_values:
                with self.subTest(value=value):
                    config_path.write_text(
                        yaml.safe_dump({'segment': value}),
                        encoding='utf-8',
                    )
                    with self.assertRaisesRegex(ConfigurationError, 'integer from 0 to 5'):
                        ConfigurationLoader().load(CliOverrides(config=str(config_path)))

    def test_rejects_invalid_segment_directory_values(self):
        invalid_values = ['', None, 1]
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            for value in invalid_values:
                with self.subTest(value=value):
                    config_path.write_text(
                        yaml.safe_dump({'segment_dir': value}),
                        encoding='utf-8',
                    )
                    with self.assertRaisesRegex(ConfigurationError, "segment_dir.*non-empty string"):
                        ConfigurationLoader().load(CliOverrides(config=str(config_path)))


class TestFiltersConfiguration(unittest.TestCase):
    def test_loads_filters_from_yaml(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            config_path.write_text(yaml.safe_dump({
                'filters': [r'\.(py|js)$', r'\.(php|ts)$'],
            }), encoding='utf-8')

            config = ConfigurationLoader().load(CliOverrides(config=str(config_path)))

        self.assertEqual(
            config.filters,
            [r'\.(py|js)$', r'\.(php|ts)$'],
        )

    def test_appends_cli_filters_after_yaml_filters(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / 'config.yaml'
            config_path.write_text(yaml.safe_dump({'filters': ['yaml']}), encoding='utf-8')

            config = ConfigurationLoader().load(
                CliOverrides(config=str(config_path), filters=['cli-first', 'cli-second'])
            )

        self.assertEqual(config.filters, ['yaml', 'cli-first', 'cli-second'])
