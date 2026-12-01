# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
import os
import subprocess
import sys
import unittest
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
import yaml

from tskel import GeneratorConfig, cli, create_generator
from tskel.find_rules import FindRule, FindTarget
from tskel.output.report import ReportBuilder


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / 'src'
CLI_MODULE = 'tskel.cli'


class TestReportBuilderStatus(unittest.TestCase):
    def test_status_reports_output_directories_and_file_count(self):
        output_file = PROJECT_ROOT / 'context.md'
        partition_directory = PROJECT_ROOT / '.tskel'
        output_directory_text = os.path.relpath(
            output_file.parent,
            start=os.getcwd(),
        ).replace(os.sep, '/') + '/'
        partition_directory_text = os.path.relpath(
            partition_directory,
            start=os.getcwd(),
        ).replace(os.sep, '/') + '/'

        result = ReportBuilder().build_status(
            str(output_file),
            [str(PROJECT_ROOT / 'examples' / 'basic')],
            'Source files: 2 files',
            output_file_count=3,
            partition_directory=str(partition_directory),
        )

        self.assertIn('Output file: context.md', result)
        self.assertIn(f'Output directory: {output_directory_text}', result)
        self.assertIn(f'Partition directory: {partition_directory_text}', result)
        self.assertIn('Output files: 3 files', result)

    def test_builds_status_in_requested_context_completion_format(self):
        target = PROJECT_ROOT / 'examples' / 'basic'
        output_file = PROJECT_ROOT / 'context.md'
        report = 'Source files: 1 files / 0.02 KB'
        report_builder = ReportBuilder()

        self.assertTrue(hasattr(report_builder, 'build_status'))
        result = report_builder.build_status(str(output_file), [str(target)], report)

        self.assertEqual(
            result,
            'Completed generating the code outline.\n'
            '\n'
            'Output file: context.md\n'
            f"Output directory: {os.path.relpath(output_file.parent, start=os.getcwd()).replace(os.sep, '/')}/\n"
            'Output files: 1 file\n'
            'Format: text\n'
            'Style: auto\n'
            f'{report}\n'
            f"Source path: {os.path.relpath(target, start=os.getcwd()).replace(os.sep, '/')}/\n",
        )


class TestTskelCli(unittest.TestCase):
    def test_multiple_paths_write_segment_documents(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            paths = [root / 'dir1', root / 'dir2']
            for directory, name in zip(paths, ['First', 'Second']):
                directory.mkdir()
                (directory / 'sample.py').write_text(f'class {name}: pass\n', encoding='utf-8')

            result = self._run_cli(paths[0], root, str(paths[1]), '--segment=1', '--file')

            self.assertEqual(result.returncode, 0, result.stderr)
            index = (root / '.tskel.txt').read_text(encoding='utf-8')
            self.assertIn('[dir1.txt](.tskel/dir1.txt)', index)
            self.assertIn('[dir2.txt](.tskel/dir2.txt)', index)
            self.assertIn('class First:', (root / '.tskel' / 'dir1.txt').read_text(encoding='utf-8'))
            self.assertIn('class Second:', (root / '.tskel' / 'dir2.txt').read_text(encoding='utf-8'))
            self.assertIn('Source paths:\n  - dir1/\n  - dir2/', result.stderr)
            self.assertIn('Output files: 3 files', result.stdout)

    def test_multiple_paths_print_combined_document(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            first = root / 'dir1'
            second = root / 'dir2'
            first.mkdir()
            second.mkdir()
            (first / 'sample.py').write_text('class First: pass\n', encoding='utf-8')
            (second / 'sample.py').write_text('class Second: pass\n', encoding='utf-8')
            result = self._run_cli(first, root, str(second))

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('class First:', result.stdout)
            self.assertIn('class Second:', result.stdout)
            self.assertIn('Source files: 2 files', result.stderr)
            self.assertFalse((root / '.tskel.txt').exists())

    def test_yaml_paths_are_used_without_cli_paths(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for name in ('dir1', 'dir2'):
                directory = root / name
                directory.mkdir()
                (directory / 'sample.py').write_text('class Sample: pass\n', encoding='utf-8')
            config_path = root / 'tskel.yaml'
            config_path.write_text(yaml.safe_dump({'paths': ['dir1', 'dir2']}), encoding='utf-8')
            (root / 'unselected.py').write_text('class Unselected: pass\n', encoding='utf-8')
            environment = os.environ.copy()
            environment['PYTHONPATH'] = str(SRC_ROOT)
            result = subprocess.run(
                [sys.executable, '-m', CLI_MODULE],
                cwd=root, env=environment, capture_output=True, text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Source files: 2 files', result.stderr)
        self.assertIn('## dir1/sample.py', result.stdout)
        self.assertIn('## dir2/sample.py', result.stdout)
        self.assertNotIn('Unselected', result.stdout)

    def test_cli_paths_replace_yaml_inputs(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / 'sample.py'
            source.write_text('class Sample: pass\n', encoding='utf-8')
            config_path = root / 'tskel.yaml'
            config_path.write_text(yaml.safe_dump({'paths': ['missing']}), encoding='utf-8')
            result = self._run_cli(source, root)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('class Sample:', result.stdout)

    def test_missing_path_prevents_any_output(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / 'sample.py'
            source.write_text('class Sample: pass\n', encoding='utf-8')
            result = self._run_cli(source, root, str(root / 'missing'))

            self.assertNotEqual(result.returncode, 0)
            self.assertIn('not found', result.stderr)
            self.assertFalse((root / '.tskel.txt').exists())

    def test_find_rules_disable_line_numbers_per_rule(self):
        result = self._run_find_rules(
            '# @audit: event\n',
            [
                {'id': 'plain', 'title': 'Plain', 'pattern': '@audit', 'disable_lines': True},
                {'id': 'numbered', 'title': 'Numbered', 'pattern': '@audit'},
                {'id': 'explicit', 'title': 'Explicit', 'pattern': '@audit', 'disable_lines': False},
            ],
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('### Plain\n\n@audit\n', result.stdout)
        self.assertIn('### Numbered\n\nL1 - @audit\n', result.stdout)
        self.assertIn('### Explicit\n\nL1 - @audit\n', result.stdout)

    def test_cli_handles_large_python_source_without_native_crash(self):
        with TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            source_path = directory / 'large.py'
            source = '\n'.join(
                f'def function_{index}(value: int) -> int:\n'
                f'    # TODO: keep marker {index}\n'
                f'    return value + {index}'
                for index in range(700)
            )
            source_path.write_text(source, encoding='utf-8')

            result = self._run_cli(source_path, directory)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L2 - TODO: keep marker 0', result.stdout)
        self.assertIn('L2099 - TODO: keep marker 699', result.stdout)

    def test_public_only_filters_non_public_members_and_keeps_globals(self):
        cases = [
            (
                'sample.py',
                'def _global_helper(): pass\n'
                'class Example:\n'
                '    SECRET: int = 1\n'
                '    def public_method(self): pass\n'
                '    def _protected_method(self): pass\n'
                '    def __private_method(self): pass\n',
                ['_global_helper()', 'const SECRET: int', '[public] public_method(self)'],
                ['_protected_method', '__private_method'],
            ),
            (
                'sample.js',
                'function _globalHelper() {}\n'
                'class Example { visible() {} #hidden() {} }\n',
                ['_globalHelper()', '[public] visible()'],
                ['#hidden()'],
            ),
        ]
        self._assert_public_only_filters_non_public_members(cases)

    @pytest.mark.detailed
    def test_public_only_filters_additional_languages(self):
        cases = [
            (
                'sample.ts',
                'function _globalHelper() {}\n'
                'class Example { public visible(): void {} private hidden(): void {} '
                'protected alsoHidden(): void {} #hashHidden(): void {} }\n',
                ['_globalHelper()', '[public] visible(): void'],
                ['hidden(): void', 'alsoHidden(): void', '#hashHidden(): void'],
            ),
            (
                'sample.php',
                '<?php\n'
                'function _global_helper() {}\n'
                'class Example {\n'
                '    public function visible(): void {}\n'
                '    private function hidden(): void {}\n'
                '    protected function alsoHidden(): void {}\n'
                '}\n',
                ['_global_helper()', '[public] visible(): void'],
                ['[private] hidden(): void', '[protected] alsoHidden(): void'],
            ),
            (
                'Example.java',
                'class Example {\n'
                '    public void visible() {}\n'
                '    private void hidden() {}\n'
                '    protected void alsoHidden() {}\n'
                '    void packageMethod() {}\n'
                '    private Example() {}\n'
                '}\n'
                'interface Reader { void implicitPublic(); }\n',
                ['[public] visible(): void', 'implicitPublic(): void'],
                ['[private] hidden(): void', '[protected] alsoHidden(): void',
                 'packageMethod(): void', 'Example()'],
            ),
        ]
        self._assert_public_only_filters_non_public_members(cases)

    def _assert_public_only_filters_non_public_members(
        self, cases: list[tuple[str, str, list[str], list[str]]]
    ) -> None:
        """Check public-only output for the given language fixtures."""
        for filename, source, included, excluded in cases:
            with self.subTest(language=Path(filename).suffix), TemporaryDirectory() as temp_dir:
                directory = Path(temp_dir)
                source_path = directory / filename
                config_path = directory / 'config.yaml'
                source_path.write_text(source, encoding='utf-8')
                config_path.write_text(
                    yaml.safe_dump({'public_only': True}), encoding='utf-8'
                )

                result = self._run_cli(
                    source_path,
                    directory,
                    '--config',
                    str(config_path),
                )

            self.assertEqual(result.returncode, 0, result.stderr)
            for signature in included:
                self.assertIn(signature, result.stdout)
            for signature in excluded:
                self.assertNotIn(signature, result.stdout)

    def test_public_only_false_preserves_non_public_methods(self):
        source = (
            'class Example:\n'
            '    def _protected_method(self): pass\n'
            '    def __private_method(self): pass\n'
        )
        with TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            source_path = directory / 'sample.py'
            config_path = directory / 'config.yaml'
            source_path.write_text(source, encoding='utf-8')
            config_path.write_text(
                yaml.safe_dump({'public_only': False}), encoding='utf-8'
            )

            result = self._run_cli(
                source_path,
                directory,
                '--config',
                str(config_path),
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('[protected] _protected_method(self)', result.stdout)
        self.assertIn('[private] __private_method(self)', result.stdout)

    def test_public_only_cli_flags_override_yaml(self):
        source = (
            'class Example:\n'
            '    def visible(self): pass\n'
            '    def _protected_method(self): pass\n'
        )
        with TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            source_path = directory / 'sample.py'
            config_path = directory / 'config.yaml'
            source_path.write_text(source, encoding='utf-8')

            config_path.write_text(
                yaml.safe_dump({'public_only': False}), encoding='utf-8'
            )
            enabled_result = self._run_cli(
                source_path,
                directory,
                '--config',
                str(config_path),
                '--public_only',
            )

            config_path.write_text(
                yaml.safe_dump({'public_only': True}), encoding='utf-8'
            )
            preserved_result = self._run_cli(
                source_path,
                directory,
                '--config',
                str(config_path),
            )

        self.assertEqual(enabled_result.returncode, 0, enabled_result.stderr)
        self.assertNotIn('_protected_method', enabled_result.stdout)
        self.assertEqual(preserved_result.returncode, 0, preserved_result.stderr)
        self.assertNotIn('_protected_method', preserved_result.stdout)

    def test_public_only_flag_leaves_following_path_positional(self):
        parser = cli._build_arg_parser()
        self.assertIsNone(parser.parse_args([]).public_only)
        self.assertTrue(parser.parse_args(['--public-only']).public_only)
        for option in ('--public_only', '--public-only'):
            with self.subTest(option=option):
                args = parser.parse_args([option, 'src'])
                self.assertIs(args.public_only, True)
                self.assertEqual(args.paths, ['src'])

    def test_public_only_rejects_values_at_argument_parser(self):
        parser = cli._build_arg_parser()
        for option in ('--public-only=true', '--no-public-only'):
            with self.subTest(option=option), self.assertRaises(SystemExit) as error:
                parser.parse_args([option])
            self.assertEqual(error.exception.code, 2)

    @pytest.mark.detailed
    def test_public_only_rejects_values_and_negative_flags(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for option in (
                '--public_only=true', '--public_only=false', '--public_only=0',
                '--public-only=true', '--public-only=false', '--public-only=invalid',
                '--no-public_only', '--no-public-only',
            ):
                with self.subTest(option=option):
                    result = self._run_cli(root, root, option)
                    self.assertEqual(result.returncode, 2)
                    if '=' in option:
                        self.assertIn('ignored explicit argument', result.stderr)
                    else:
                        self.assertIn(f'unrecognized arguments: {option}', result.stderr)

    def test_sample_builtin_tags_follow_comment_tag_lines_setting(self):
        config = yaml.safe_load((PROJECT_ROOT / 'examples' / 'basic' / 'tskel.yaml').read_text(encoding='utf-8'))
        with TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            config_path = directory / 'sample.yaml'
            for enabled in (False, True):
                with self.subTest(comment_tag_lines=enabled):
                    config['comment_tag']['enable'] = enabled
                    config_path.write_text(yaml.safe_dump(config), encoding='utf-8')
                    result = self._run_cli(
                        PROJECT_ROOT / 'examples' / 'basic' / 'sample.py', directory,
                        '--config', str(config_path),
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual('### Comment Tags' in result.stdout, enabled)
                    self.assertEqual('L7 - TODO: This todo test.' in result.stdout, enabled)
                    self.assertEqual('L8 - FIXME: This fix test.' in result.stdout, enabled)

    def test_shared_rules_file_matches_each_language_sample(self):
        result = self._run_cli(
            PROJECT_ROOT / 'examples' / 'basic',
            PROJECT_ROOT,
            '--config',
            str(PROJECT_ROOT / 'examples' / 'basic' / 'tskel_rules.yaml'),
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        document = result.stdout
        self.assertEqual(document.count('### Audit Markers'), 5)
        self.assertEqual(document.count('### Debug Calls'), 5)
        self.assertEqual(document.count('### Legacy References'), 5)
        self.assertIn('L2 - @audit: job queued successfully', document)
        self.assertEqual(document.count('### Multiline Audit'), 2)
        self.assertIn(
            '### Multiline Audit\n\nL4 -\n@audit: retry attempt\n * after timeout',
            document,
        )
        python_document = document.split('## sample.py [entry]\n', 1)[1]
        self.assertRegex(
            python_document,
            r'### Multiline Audit\n\nL\d+ -\n@audit: track greeting output\n\s+after formatting the recipient\.',
        )
        for filename in ('sample.py', 'sample.js', 'sample.ts', 'sample.java', 'sample.php'):
            self.assertIn(f'## {filename}', document)

    def _run_find_rules(self, source, rules, filename='sample.py', comment_tag_lines=False):
        with TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            path = directory / filename
            path.write_bytes(source.encode('utf-8'))
            generator = create_generator(GeneratorConfig(enable_comment=False, style="simple",
                comment_tag_lines=comment_tag_lines,
                find_rules=self._compile_test_rules(rules),
            ))
            try:
                document = generator.generate([str(path)])
            except ValueError as error:
                return subprocess.CompletedProcess(
                    [], 1, '', f'Error: {path.name}: {error}'
                )
            return subprocess.CompletedProcess([], 0, document, '')

    def _compile_test_rules(self, rules):
        return [
            FindRule(
                rule['id'],
                rule['title'],
                re.compile(rule['pattern']),
                FindTarget(rule.get('target', 'all')),
                rule.get('disable_lines', False),
                rule.get('whole_line', False),
            )
            for rule in rules
        ]

    def test_find_rules_filter_mixed_lines(self):
        result = self._run_find_rules(
            'print("ready")  # @audit: event\nlabel = "@audit: text"\n',
            [
                {'id': 'audit', 'title': 'Audit', 'pattern': r'@audit\b', 'target': 'comment'},
                {'id': 'debug', 'title': 'Debug', 'pattern': r'\bprint\b', 'target': 'non_comment'},
                {'id': 'absent', 'title': 'Absent', 'pattern': 'legacy'},
            ],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('### Audit\n\nL1 - @audit', result.stdout)
        self.assertIn('### Debug\n\nL1 - print', result.stdout)
        self.assertNotIn('### Absent', result.stdout)
        self.assertNotIn('L2 -', result.stdout)
        self.assertLess(result.stdout.index('### Audit'), result.stdout.index('### Debug'))
        self.assertLess(result.stdout.index('### Debug'), result.stdout.index('(no definitions found)'))

    def test_find_rules_output_matched_text_only_by_default(self):
        result = self._run_find_rules(
            'prefix = "@audit: event suffix"\n',
            [{
                'id': 'audit',
                'title': 'Audit',
                'pattern': r'@audit:\s*event',
                'target': 'non_comment',
            }],
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L1 - @audit: event', result.stdout)
        self.assertNotIn('prefix =', result.stdout)

    def test_find_rules_can_output_the_whole_source_line(self):
        result = self._run_find_rules(
            'before; /* @audit: event */ after;\n',
            [{
                'id': 'audit',
                'title': 'Audit',
                'pattern': r'@audit:\s*event',
                'target': 'comment',
                'whole_line': True,
            }],
            'sample.js',
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L1 - before; /* @audit: event */ after;', result.stdout)

    def test_find_rules_whole_line_covers_multiline_match(self):
        result = self._run_find_rules(
            'before; /* @audit: first\n * second */ after;\n',
            [{
                'id': 'audit',
                'title': 'Audit',
                'pattern': r'@audit:\s*first\s*\*\s*second',
                'target': 'comment',
                'whole_line': True,
            }],
            'sample.js',
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            'L1 -\nbefore; /* @audit: first\n * second */ after;',
            result.stdout,
        )

    def test_find_rules_do_not_join_selected_statements(self):
        result = self._run_find_rules(
            'first = 1; second = 2\n',
            [{'id': 'joined', 'title': 'Joined', 'pattern': r'first.*second'}],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('### Joined', result.stdout)

    def test_find_rules_report_each_selected_node_on_same_line(self):
        result = self._run_find_rules(
            '/* @audit first *//* @audit second */',
            [
                {'id': 'audit', 'title': 'Audit', 'pattern': '@audit'},
                {'id': 'second', 'title': 'Second', 'pattern': 'second'},
            ],
            'sample.js',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L1 - @audit\nL1 - @audit', result.stdout)
        self.assertIn('### Second\n\nL1 - second', result.stdout)

    def test_builtin_tags_include_python_docstrings(self):
        result = self._run_find_rules(
            '"""\n# TODO: documentation\n"""\nprint("# TODO: string") # TODO: actual\n',
            [],
            comment_tag_lines=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L2 - TODO: documentation', result.stdout)
        self.assertIn('L4 - TODO: actual', result.stdout)
        self.assertNotIn('TODO: string', result.stdout)

    def test_find_rules_preserve_unicode_crlf_line_numbers(self):
        result = self._run_find_rules(
            '"""@audit documentation"""\r\n'
            'label = "# @audit"; print("example") # @audit: event\r\n',
            [
                {'id': 'comments', 'title': 'Comments', 'pattern': '@audit', 'target': 'comment'},
                {'id': 'strings', 'title': 'Strings', 'pattern': '@audit', 'target': 'non_comment'},
            ],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('### Comments\n\nL1 - @audit\nL2 - @audit', result.stdout)
        self.assertIn('### Strings', result.stdout)
        self.assertIn('L2 - @audit', result.stdout)

    def test_find_rules_include_ordinary_literal_and_text_nodes(self):
        cases = [
            ('sample.py', 'value = "TOKEN"\n'),
            ('sample.js', 'const value = "TOKEN";\n'),
        ]
        self._assert_find_rules_include_ordinary_literal_and_text_nodes(cases)

    @pytest.mark.detailed
    def test_find_rules_include_additional_language_literal_and_text_nodes(self):
        cases = [
            ('sample.ts', 'const value: string = "TOKEN";\n'),
            ('sample.java', 'class Example { String value = "TOKEN"; }\n'),
            ('sample.php', '<?php $value = "TOKEN";\n'),
            ('sample.css', '.item { content: "TOKEN"; }\n'),
            ('sample.html', '<div title="TOKEN">TOKEN</div>\n'),
        ]
        self._assert_find_rules_include_ordinary_literal_and_text_nodes(cases)

    def _assert_find_rules_include_ordinary_literal_and_text_nodes(self, cases: list[tuple[str, str]]) -> None:
        """Check matching targets for the given language fixtures."""
        for filename, source in cases:
            for target in ('non_comment', 'all'):
                with self.subTest(filename=filename, target=target):
                    result = self._run_find_rules(
                        source,
                        [{
                            'id': 'literal',
                            'title': 'Literal',
                            'pattern': 'TOKEN',
                            'target': target,
                        }],
                        filename,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('### Literal', result.stdout)

    def test_find_rules_anchors_apply_to_selected_node_lines(self):
        result = self._run_find_rules(
            'foo = "hidden"\n',
            [{
                'id': 'whole_line',
                'title': 'Whole Line',
                'pattern': r'^foo.*$',
                'target': 'non_comment',
            }],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('### Whole Line\n\nL1 - foo = "hidden"', result.stdout)

    def test_find_rules_can_match_typescript_string_type_keyword(self):
        result = self._run_find_rules(
            'const value: string = "TOKEN";\n',
            [{
                'id': 'type',
                'title': 'Type',
                'pattern': r'\bstring\b',
                'target': 'non_comment',
            }],
            'sample.ts',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('### Type', result.stdout)
        self.assertIn('L1 - string', result.stdout)

    def test_find_rules_do_not_join_code_across_comment_nodes(self):
        result = self._run_find_rules(
            'const value = foo/* hidden */+bar;\n',
            [{'id': 'joined', 'title': 'Joined', 'pattern': r'foo\+bar', 'target': 'non_comment'}],
            'sample.js',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('### Joined', result.stdout)

    def test_find_rules_report_each_comment_on_same_line(self):
        result = self._run_find_rules(
            'const value = 1; /* @audit first @audit */ /* @audit second */\n',
            [{'id': 'audit', 'title': 'Audit', 'pattern': '@audit', 'target': 'comment'}],
            'sample.js',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L1 - @audit', result.stdout)
        self.assertEqual(result.stdout.count('L1 - @audit'), 2)
        self.assertEqual(result.stdout.count('L1 -'), 2)

    def test_find_rules_match_multiline_comment_lines(self):
        result = self._run_find_rules(
            '/* start\n * @audit: event\n */\n',
            [{'id': 'audit', 'title': 'Audit', 'pattern': r'(?m)\* @audit', 'target': 'comment'}],
            'sample.js',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L2 - * @audit', result.stdout)

    def test_find_rules_match_across_lines_in_one_comment_node(self):
        result = self._run_find_rules(
            '/* @audit: first line\n * second line */\n',
            [{
                'id': 'multiline',
                'title': 'Multiline',
                'pattern': r'@audit:\s*first line\s*\*\s*second line',
                'target': 'comment',
            }],
            'sample.js',
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            '### Multiline\n\nL1 -\n@audit: first line\n * second line',
            result.stdout,
        )

    def test_find_rules_keep_adjacent_comments_distinct(self):
        result = self._run_find_rules(
            '/* @audit first *//* @audit second */',
            [{'id': 'audit', 'title': 'Audit', 'pattern': '@audit', 'target': 'comment'}],
            'sample.js',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L1 - @audit\n', result.stdout)
        self.assertEqual(result.stdout.count('L1 - @audit'), 2)

    def test_find_rules_order_sections_after_builtin_tags(self):
        result = self._run_find_rules(
            '# TODO: built-in note\n# @audit: event\nclass Sample:\n    pass\n',
            [
                {'id': 'first', 'title': 'First', 'pattern': '(@audit)', 'target': 'comment'},
                {'id': 'second', 'title': 'Second', 'pattern': '@audit'},
            ],
            comment_tag_lines=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(result.stdout.index('### Comment Tags'), result.stdout.index('### First'))
        self.assertLess(result.stdout.index('### First'), result.stdout.index('### Second'))
        self.assertLess(result.stdout.index('### Second'), result.stdout.index('class Sample'))
        self.assertEqual(result.stdout.count('L2 - @audit'), 2)

    def test_find_rules_do_not_match_across_physical_lines(self):
        result = self._run_find_rules(
            '# @audit\n# event\n',
            [{'id': 'multiline', 'title': 'Multiline', 'pattern': r'(?s)@audit.*event'}],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('### Multiline', result.stdout)

    def test_find_rules_search_entire_source_without_comments(self):
        result = self._run_find_rules(
            'legacy_client = 1\nlegacy_client += 1',
            [{'id': 'legacy', 'title': 'Legacy', 'pattern': 'legacy_client', 'target': 'non_comment'}],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L1 - legacy_client', result.stdout)
        self.assertIn('L2 - legacy_client', result.stdout)

    def test_find_rules_use_span_anchors(self):
        result = self._run_find_rules(
            'print("ready") # @audit: event',
            [{'id': 'audit', 'title': 'Audit', 'pattern': r'^# @audit', 'target': 'comment'}],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L1 - # @audit', result.stdout)

    def test_find_rules_allow_all_target_on_parse_errors(self):
        result = self._run_find_rules(
            'def broken(\n# @audit\n',
            [{'id': 'audit', 'title': 'Audit', 'pattern': '@audit'}],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('L2 - @audit', result.stdout)

    def test_find_rules_reject_classification_on_parse_errors(self):
        for target in ['comment', 'non_comment']:
            with self.subTest(target=target):
                result = self._run_find_rules(
                    'def broken(\n# @audit\n',
                    [{'id': 'audit', 'title': 'Audit', 'pattern': '@audit', 'target': target}],
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('sample.py', result.stderr)
                self.assertIn('parse errors', result.stderr)
                self.assertNotIn('Traceback', result.stderr)

    @pytest.mark.detailed
    def test_find_rules_support_language_comment_types(self):
        cases = [
            ('sample.java', '/* @audit block */\nclass Sample {} // @audit inline\n'),
            ('sample.ts', '/* @audit block */\nconst value: number = 1; // @audit inline\n'),
            ('sample.php', '<?php /* @audit block */\necho 1; // @audit inline\n'),
            ('sample.css', '/* @audit block */\n.sample { color: red; } /* @audit inline */\n'),
            ('sample.html', '<!-- @audit block -->\n<div>text</div><!-- @audit inline -->\n'),
        ]
        for filename, source in cases:
            with self.subTest(filename=filename):
                result = self._run_find_rules(source, [
                    {'id': 'audit', 'title': 'Audit', 'pattern': '@audit', 'target': 'comment'},
                ], filename)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('L1 -', result.stdout)
                self.assertIn('L2 -', result.stdout)

    def test_comment_tag_lines_include_line_numbers_by_default(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# TODO: Keep this note.\nclass Sample:\n    pass\n',
                encoding='utf-8',
            )

            result = self._run_cli(source_path, temp_path)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('L1 - TODO: Keep this note.', result.stdout)
            self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_comment_and_gitignore_parse_boolean_values(self):
        parser = cli._build_arg_parser()
        for option, attribute in (('comment', 'enable_comment'), ('gitignore', 'gitignore')):
            for expected, values in (
                (True, ('y', 'yes', 't', 'true', 'on', '1', 'TRUE')),
                (False, ('n', 'no', 'f', 'false', 'off', '0', 'FALSE')),
            ):
                for value in values:
                    with self.subTest(option=option, value=value):
                        args = parser.parse_args([f'--{option}={value}'])
                        self.assertEqual(getattr(args, attribute), expected)

    @pytest.mark.detailed
    def test_comment_argument_overrides_yaml_enable(self):
        cases = [
            (('--comment', 'false'), True, False),
            (('--comment=false',), True, False),
            (('--comment', 'true'), False, True),
            (('--comment',), False, True),
        ]
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source_path = root / 'sample.py'
            source_path.write_text(
                '# Sample documentation\nclass Sample:\n    pass\n',
                encoding='utf-8',
            )
            config_path = root / 'custom.yaml'
            for arguments, yaml_enabled, expected_enabled in cases:
                with self.subTest(arguments=arguments):
                    config_path.write_text(
                        yaml.safe_dump({'comment': {'enable': yaml_enabled, 'scope': ['class']}}),
                        encoding='utf-8',
                    )
                    result = self._run_cli(
                        source_path, root, '--config', str(config_path),
                        *arguments, '--comment_scope=class',
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual('Sample documentation' in result.stdout, expected_enabled)
                    self.assertIn('class Sample:', result.stdout)
                    self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_comment_argument_omission_preserves_yaml_enable(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source_path = root / 'sample.py'
            source_path.write_text(
                '# Sample documentation\nclass Sample:\n    pass\n',
                encoding='utf-8',
            )
            config_path = root / 'custom.yaml'
            for enabled in (True, False):
                with self.subTest(enabled=enabled):
                    config_path.write_text(
                        yaml.safe_dump({'comment': {'enable': enabled}}),
                        encoding='utf-8',
                    )
                    result = self._run_cli(
                        source_path, root, '--config', str(config_path),
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual('Sample documentation' in result.stdout, enabled)
                    self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_comment_argument_rejects_invalid_values(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source_path = root / 'sample.py'
            source_path.write_text('class Sample:\n    pass\n', encoding='utf-8')
            for value in ('maybe', '2', ''):
                with self.subTest(value=value):
                    result = self._run_cli(source_path, root, f'--comment={value}')
                    self.assertEqual(result.returncode, 2)
                    self.assertIn('argument --comment: invalid ', result.stderr)
                    self.assertIn(repr(value), result.stderr)
                    self.assertEqual(result.stdout, '')

    def test_enable_comment_defaults_to_all_scopes(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# Global documentation\n'
                'def greet():\n'
                '    pass\n\n'
                '# Class documentation\n'
                'class Sample:\n'
                '    # Method documentation\n'
                '    def run(self):\n'
                '        pass\n',
                encoding='utf-8',
            )
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: false\n'
                'comment:\n'
                '  enable: true\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--config',
                str(config_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('// Global documentation', result.stdout)
            self.assertIn('// Class documentation', result.stdout)
            self.assertIn('// Method documentation', result.stdout)

    def test_gitignore_rejects_invalid_values(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            result = self._run_cli(root, root, '--gitignore=invalid')
        self.assertEqual(result.returncode, 2)
        self.assertIn('argument --gitignore: invalid ', result.stderr)

    def test_gitignore_controls_ignored_files(self):
        self._assert_gitignore_controls_ignored_files([
            ((), None, False),
            (('--gitignore', 'false'), False, True),
        ])

    @pytest.mark.detailed
    def test_gitignore_additional_option_combinations(self):
        self._assert_gitignore_controls_ignored_files([
            ((), False, False),
            (('--gitignore',), False, False),
            (('--gitignore=true',), False, False),
            (('--gitignore=0',), False, True),
            ((), True, True),
            (('--gitignore=true',), True, False),
            (('--gitignore',), True, False),
        ])

    def _assert_gitignore_controls_ignored_files(
        self, cases: list[tuple[tuple[str, ...], bool | None, bool]]
    ) -> None:
        """Check Gitignore behavior for the given CLI and YAML combinations."""
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            (temp_path / '.gitignore').write_text('ignored.py\n', encoding='utf-8')
            (temp_path / 'ignored.py').write_text(
                'class Ignored:\n    pass\n',
                encoding='utf-8',
            )
            (temp_path / 'visible.py').write_text(
                'class Visible:\n    pass\n',
                encoding='utf-8',
            )

            for arguments, yaml_disabled, includes_ignored in cases:
                with self.subTest(arguments=arguments, yaml_disabled=yaml_disabled):
                    (temp_path / 'tskel.yaml').write_text(
                        yaml.safe_dump({} if yaml_disabled is None else {'disable_gitignore': yaml_disabled}),
                        encoding='utf-8',
                    )
                    result = self._run_cli(temp_path, temp_path, *arguments)

                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual('ignored.py' in result.stdout, includes_ignored)
                    self.assertIn('visible.py', result.stdout)

    def test_cli_excludes_can_be_repeated(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            for name in ('first.py', 'second.py', 'visible.py'):
                (temp_path / name).write_text('class Sample: pass\n', encoding='utf-8')

            result = self._run_cli(
                temp_path,
                temp_path,
                '--exclude', 'first',
                '--exclude', 'second',
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('visible.py', result.stdout)
        self.assertNotIn('first.py', result.stdout)
        self.assertNotIn('second.py', result.stdout)

    def test_cli_filters_can_be_repeated_and_override_excludes(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            for name in ('first.py', 'second.py', 'outside.py'):
                (temp_path / name).write_text('class Sample: pass\n', encoding='utf-8')

            result = self._run_cli(
                temp_path,
                temp_path,
                '--filter', r'first\.py$',
                '--filter', r'second\.py$',
                '--exclude', r'first\.py$',
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('first.py', result.stdout)
        self.assertIn('second.py', result.stdout)
        self.assertNotIn('outside.py', result.stdout)

    def test_excludes_help_keeps_regex_examples(self):
        help_text = cli._build_arg_parser().format_help()

        self.assertIn('--exclude PATTERN', help_text)
        self.assertIn('--filter PATTERN', help_text)
        self.assertIn('"abc", "(abc1|abc2)"', help_text)

    def test_yaml_excludes_accept_multiple_rules(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            for name in ('first.py', 'second.py', 'visible.py'):
                (temp_path / name).write_text('class Sample: pass\n', encoding='utf-8')
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: false\n'
                'excludes:\n'
                '  - first\n'
                '  - second\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                temp_path,
                temp_path,
                '--config',
                str(config_path),
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('visible.py', result.stdout)
        self.assertNotIn('first.py', result.stdout)
        self.assertNotIn('second.py', result.stdout)

    def test_yaml_can_disable_excludes_default_and_keep_custom_excludes(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            build_dir = temp_path / 'build'
            custom_dir = temp_path / 'custom'
            build_dir.mkdir()
            custom_dir.mkdir()
            (build_dir / 'generated.py').write_text(
                'class Generated: pass\n',
                encoding='utf-8',
            )
            (custom_dir / 'ignored.py').write_text(
                'class Ignored: pass\n',
                encoding='utf-8',
            )
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: false\n'
                'disable_excludes_default: true\n'
                'excludes:\n'
                '  - custom(/|$)\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                temp_path,
                temp_path,
                '--config',
                str(config_path),
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('build/generated.py', result.stdout)
        self.assertNotIn('ignored.py', result.stdout)

    def test_sample_yaml_filters_paths_and_overrides_excludes(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            fixtures_dir = temp_path / 'fixtures'
            fixtures_dir.mkdir()
            (temp_path / 'sample.py').write_text('class Selected: pass\n', encoding='utf-8')
            (temp_path / 'visible.py').write_text('class OutsideFilter: pass\n', encoding='utf-8')
            (fixtures_dir / 'sample.py').write_text(
                'class IncludedDespiteExclude: pass\n',
                encoding='utf-8',
            )
            (fixtures_dir / 'ignored.py').write_text('class Ignored: pass\n', encoding='utf-8')

            result = self._run_cli(
                temp_path,
                temp_path,
                '--config',
                str(PROJECT_ROOT / 'examples' / 'basic' / 'tskel.yaml'),
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('## sample.py', result.stdout)
        self.assertIn('fixtures/sample.py', result.stdout)
        self.assertNotIn('visible.py', result.stdout)
        self.assertNotIn('ignored.py', result.stdout)

    def test_bare_file_writes_default_filename(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('def greet():\n    pass\n', encoding='utf-8')

            result = self._run_cli(source_path, temp_path, '--file')

            output_path = temp_path / '.tskel.txt'
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(output_path.is_file())
            output_text = output_path.read_text(encoding='utf-8')
            self.assertIn('greet()', output_text)
            source_size_kb = len('def greet():\n    pass\n'.encode('utf-8')) / 1024
            self.assertEqual(
                result.stdout.rstrip('\n'),
                f"Output file: .tskel.txt\n"
                f"Output directory: ./\n"
                f"Output files: 1 file",
            )
            self.assertEqual(
                result.stderr,
                f"Completed generating the code outline.\n"
                f"\n"
                f"Format: text\n"
                f"Style: simple\n"
                f"Source files: 1 files / {source_size_kb:.2f} KB\n"
                f"Source path: sample.py\n\n",
            )
            self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_default_display_separates_status_from_standard_output(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('def greet():\n    pass\n', encoding='utf-8')

            result = self._run_cli(source_path, temp_path)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(result.stdout.startswith('## sample.py'))
            self.assertIn('greet()', result.stdout)
            self.assertNotIn('Completed generating the code outline.', result.stdout)
            self.assertNotIn('Output file:', result.stdout)
            self.assertNotIn('Output directory:', result.stdout)
            self.assertNotIn('Output files:', result.stdout)
            self.assertFalse((temp_path / '.tskel.txt').exists())
            self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_file_option_writes_requested_filename(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('def greet():\n    pass\n', encoding='utf-8')

            result = self._run_cli(source_path, temp_path, '--file', 'context.md')

            output_path = temp_path / 'context.md'
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(output_path.is_file())
            self.assertIn('greet()', output_path.read_text(encoding='utf-8'))
            self.assertFalse((temp_path / '.tskel.txt').exists())
            self.assertIn('Output file: context.md', result.stdout)
            self.assertIn('Source path: sample.py', result.stderr)
            self.assertIn('Source files: 1 files', result.stderr)
            self.assertIn('Source files: 1 files / ', result.stderr)

    def test_directory_status_uses_relative_target_and_filename_only(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            samples_path = temp_path / 'samples'
            samples_path.mkdir()
            (samples_path / 'sample.py').write_text('def greet():\n    pass\n', encoding='utf-8')
            (samples_path / 'sample.js').write_text('function greet() {}\n', encoding='utf-8')

            result = self._run_cli(Path('samples'), temp_path, '--file')

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Output file: .tskel.txt', result.stdout)
            self.assertIn('Source path: samples/', result.stderr)
            self.assertIn('Source files: 2 files', result.stderr)
            self.assertNotIn('sample.js', result.stdout)
            self.assertNotIn('sample.py', result.stdout)
            self.assertNotIn('Classes:', result.stdout)

    def test_default_tskel_yaml_can_select_print_mode(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# Sample documentation\nclass Sample:\n    pass\n',
                encoding='utf-8',
            )
            (temp_path / 'tskel.yaml').write_text(
                'file: false\n'
                'comment:\n'
                '  enable: true\n'
                '  scope:\n'
                '    - all\n',
                encoding='utf-8',
            )

            result = self._run_cli(source_path, temp_path)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(result.stdout.startswith('## sample.py'))
            self.assertIn('// Sample documentation', result.stdout)
            self.assertIn('Source files: 1 files', result.stderr)
            self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))
            self.assertFalse((temp_path / '.tskel.txt').exists())

    def test_yaml_comment_tag_lines_enable_line_numbers(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# TODO: Keep this note.\nclass Sample:\n    pass\n',
                encoding='utf-8',
            )
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: false\n'
                'comment_tag:\n'
                '  enable: true\n'
                '  disable_lines: false\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--config',
                str(config_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('L1 - TODO: Keep this note.', result.stdout)
            self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_yaml_comment_tag_disable_lines_hides_only_the_prefix(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('# TODO: Keep this note.\n', encoding='utf-8')
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: false\n'
                'comment_tag:\n'
                '  enable: true\n'
                '  disable_lines: true\n',
                encoding='utf-8',
            )

            result = self._run_cli(source_path, temp_path, '--config', str(config_path))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('### Comment Tags', result.stdout)
        self.assertIn('\nTODO: Keep this note.\n', result.stdout)
        self.assertNotIn('L1 - TODO: Keep this note.', result.stdout)

    def test_documentation_comments_are_enabled_by_default(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('# Sample documentation\nclass Sample:\n    pass\n', encoding='utf-8')

            result = self._run_cli(source_path, temp_path)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('// Sample documentation', result.stdout)

    def test_yaml_comment_tag_lines_false_omits_comment_tag_section(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# TODO: Keep this note.\nclass Sample:\n    pass\n',
                encoding='utf-8',
            )
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: false\n'
                'comment:\n'
                '  enable: false\n'
                'comment_tag:\n'
                '  enable: false\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--config',
                str(config_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('### Comment Tags', result.stdout)
            self.assertNotIn('TODO: Keep this note.', result.stdout)
            self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_explicit_config_path_is_loaded(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('class Sample:\n    pass\n', encoding='utf-8')
            config_path = temp_path / 'custom.yaml'
            config_path.write_text('file: false\nlang: py\n', encoding='utf-8')

            result = self._run_cli(source_path, temp_path, '--config', str(config_path))

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('class Sample:', result.stdout)
            self.assertTrue(result.stdout.startswith('## sample.py'))
            self.assertIn('Source files: 1 files', result.stderr)
            self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_cli_values_override_yaml_values(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# Sample documentation\nclass Sample:\n    pass\n',
                encoding='utf-8',
            )
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: false\n'
                'comment:\n'
                '  enable: false\n'
                '  scope: []\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--config',
                str(config_path),
                '--comment',
                '--comment_scope=all',
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('// Sample documentation', result.stdout)
            self.assertIn('Source files: 1 files', result.stderr)
            self.assertTrue(result.stderr.startswith('Completed generating the code outline.\n\nFormat: '))

    def test_cli_comment_scope_selects_only_requested_definition_types(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# Global documentation\n'
                'def greet():\n'
                '    pass\n\n'
                '# Class documentation\n'
                'class Sample:\n'
                '    # Method documentation\n'
                '    def run(self):\n'
                '        pass\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--comment',
                '--comment_scope=class',
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('// Class documentation', result.stdout)
            self.assertNotIn('// Global documentation', result.stdout)
            self.assertNotIn('// Method documentation', result.stdout)

    def test_cli_comment_scope_can_select_global_comments(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# Global documentation\n'
                'def greet():\n'
                '    pass\n\n'
                '# Class documentation\n'
                'class Sample:\n'
                '    pass\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--comment',
                '--comment_scope=global',
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('// Global documentation', result.stdout)
            self.assertNotIn('// Class documentation', result.stdout)

    def test_yaml_comment_scope_is_an_enum_name_list(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text(
                '# Global documentation\n'
                'def greet():\n'
                '    pass\n\n'
                '# Class documentation\n'
                'class Sample:\n'
                '    # Method documentation\n'
                '    def run(self):\n'
                '        pass\n',
                encoding='utf-8',
            )
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: false\n'
                'comment:\n'
                '  enable: true\n'
                '  scope:\n'
                '    - class\n'
                '    - method\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--config',
                str(config_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('// Global documentation', result.stdout)
            self.assertIn('// Class documentation', result.stdout)
            self.assertIn('// Method documentation', result.stdout)

    def test_invalid_comment_scope_is_rejected(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('class Sample:\n    pass\n', encoding='utf-8')
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'comment:\n'
                '  enable: true\n'
                '  scope:\n'
                '    - property\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--config',
                str(config_path),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unsupported value 'property'", result.stderr)

    def test_cli_bare_file_overrides_yaml_filename(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('class Sample:\n    pass\n', encoding='utf-8')
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: configured.md\n',
                encoding='utf-8',
            )

            result = self._run_cli(
                source_path,
                temp_path,
                '--config',
                str(config_path), '--file',
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('class Sample:', (temp_path / '.tskel.txt').read_text(encoding='utf-8'))
            self.assertFalse((temp_path / 'configured.md').exists())

    def test_invalid_yaml_file_is_rejected(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('class Sample:\n    pass\n', encoding='utf-8')
            config_path = temp_path / 'custom.yaml'
            config_path.write_text(
                'file: []\n',
                encoding='utf-8',
            )

            result = self._run_cli(source_path, temp_path, '--config', str(config_path))

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("'file' must be a boolean or a non-empty filename", result.stderr)

    def test_missing_explicit_config_is_rejected(self):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / 'sample.py'
            source_path.write_text('class Sample:\n    pass\n', encoding='utf-8')

            result = self._run_cli(
                source_path,
                temp_path,
                '--config',
                str(temp_path / 'missing.yaml'),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn('was not found', result.stderr)

    def test_segment_writes_index_and_depth_one_partitions(self):
        with TemporaryDirectory() as temp_dir:
            working_directory = Path(temp_dir)
            target = working_directory / 'source'
            alpha = target / 'alpha'
            alpha_deep = alpha / 'nested'
            beta = target / 'beta'
            configured_parent = working_directory / 'configured'
            output_root = working_directory / 'generated'
            alpha_deep.mkdir(parents=True)
            beta.mkdir(parents=True)
            configured_parent.mkdir()
            output_root.mkdir()
            (target / 'root.py').write_text('class Root: pass\n', encoding='utf-8')
            (alpha / 'first.py').write_text(
                'class Duplicate:\n    class Nested: pass\n',
                encoding='utf-8',
            )
            (alpha_deep / 'second.py').write_text('class Duplicate: pass\n', encoding='utf-8')
            (beta / 'third.py').write_text('class Other: pass\n', encoding='utf-8')
            stale_output = output_root / 'stale.txt'
            stale_output.write_text('keep this file', encoding='utf-8')
            config_path = working_directory / 'config.yaml'
            config_path.write_text(
                yaml.safe_dump({
                    'file': 'configured/custom.md',
                    'segment': 1,
                    'segment_dir': 'generated',
                }),
                encoding='utf-8',
            )

            result = self._run_cli(target, working_directory, '--config', str(config_path))

            index_path = configured_parent / 'custom.md'
            alpha_output = output_root / 'alpha.txt'
            beta_output = output_root / 'beta.txt'
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(index_path.is_file())
            self.assertTrue(alpha_output.is_file())
            self.assertTrue(beta_output.is_file())
            self.assertFalse((output_root / 'custom.md').exists())
            self.assertTrue(stale_output.is_file())

            index = index_path.read_text(encoding='utf-8')
            alpha_document = alpha_output.read_text(encoding='utf-8')
            root_document = (output_root / '_root.txt').read_text(encoding='utf-8')
            self.assertIn('## root.py', root_document)
            self.assertIn('class Root:', root_document)
            self.assertNotIn('## root.py', index)
            self.assertNotIn('class Root:', index)
            self.assertNotIn('Classes:', index)
            self.assertIn('[_root.txt](../generated/_root.txt)\n  Root', index)
            self.assertIn('[alpha.txt](../generated/alpha.txt)\n  Duplicate, Duplicate.Nested, Duplicate', index)
            self.assertIn('[beta.txt](../generated/beta.txt)\n  Other', index)
            self.assertIn("## alpha/first.py", alpha_document)
            self.assertIn("## alpha/nested/second.py", alpha_document)
            self.assertIn('Output file: custom.md', result.stdout)
            self.assertIn('Output directory: configured/', result.stdout)
            self.assertIn('Partition directory: generated/', result.stdout)
            self.assertIn('Output files: 4 files', result.stdout)

    def test_segment_writes_depth_two_partitions_and_keeps_shallower_files(self):
        with TemporaryDirectory() as temp_dir:
            working_directory = Path(temp_dir)
            target = working_directory / 'source'
            first_partition = target / 'abc1' / 'abc1a'
            first_deep = first_partition / 'nested'
            second_partition = target / 'abc1' / 'abc1b'
            third_partition = target / 'abc2' / 'abc2a'
            configured_parent = working_directory / 'configured'
            output_root = working_directory / 'generated'
            first_deep.mkdir(parents=True)
            second_partition.mkdir(parents=True)
            third_partition.mkdir(parents=True)
            configured_parent.mkdir()
            (target / 'root.py').write_text('class Root: pass\n', encoding='utf-8')
            (target / 'abc1' / 'direct.py').write_text('class Direct: pass\n', encoding='utf-8')
            (first_partition / 'first.py').write_text('class First: pass\n', encoding='utf-8')
            (first_deep / 'second.py').write_text('class Second: pass\n', encoding='utf-8')
            (second_partition / 'third.py').write_text('class Third: pass\n', encoding='utf-8')
            (third_partition / 'fourth.py').write_text('class Fourth: pass\n', encoding='utf-8')
            config_path = working_directory / 'config.yaml'
            config_path.write_text(
                yaml.safe_dump({
                    'file': 'configured/custom.md',
                    'segment': 2,
                    'segment_dir': 'generated',
                }),
                encoding='utf-8',
            )

            result = self._run_cli(target, working_directory, '--config', str(config_path))

            index = (configured_parent / 'custom.md').read_text(encoding='utf-8')
            first_document = (output_root / 'abc1' / 'abc1a.txt').read_text(encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((output_root / 'abc1' / 'abc1b.txt').is_file())
            self.assertTrue((output_root / 'abc2' / 'abc2a.txt').is_file())
            self.assertFalse((output_root / 'custom.md').exists())
            shallow_document = (output_root / 'abc1.txt').read_text(encoding='utf-8')
            root_document = (output_root / '_root.txt').read_text(encoding='utf-8')
            self.assertIn('## root.py', root_document)
            self.assertNotIn("## abc1/direct.py", root_document)
            self.assertIn("## abc1/direct.py", shallow_document)
            self.assertNotIn('## root.py', index)
            self.assertNotIn('class ', index)
            self.assertIn('[_root.txt](../generated/_root.txt)\n  Root', index)
            self.assertIn('[abc1.txt](../generated/abc1.txt)\n  Direct', index)
            self.assertIn('[abc1a.txt](../generated/abc1/abc1a.txt)\n  First, Second', index)
            self.assertIn('[abc1b.txt](../generated/abc1/abc1b.txt)\n  Third', index)
            self.assertIn('[abc2a.txt](../generated/abc2/abc2a.txt)\n  Fourth', index)
            self.assertIn('../generated/abc1/', index)
            self.assertIn('../generated/abc2/', index)
            self.assertIn("## abc1/abc1a/nested/second.py", first_document)

    def test_cli_segment_zero_overrides_yaml_and_uses_single_file_output(self):
        with TemporaryDirectory() as temp_dir:
            working_directory = Path(temp_dir)
            target = working_directory / 'source'
            child = target / 'child'
            child.mkdir(parents=True)
            (child / 'sample.py').write_text('class Sample: pass\n', encoding='utf-8')
            config_path = working_directory / 'config.yaml'
            config_path.write_text(
                yaml.safe_dump({
                    'file': 'legacy.md',
                    'segment': 1,
                    'segment_dir': 'generated',
                }),
                encoding='utf-8',
            )

            result = self._run_cli(
                target,
                working_directory,
                '--config',
                str(config_path),
                '--segment=0',
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((working_directory / 'legacy.md').is_file())
            self.assertFalse((working_directory / 'generated').exists())
            document = (working_directory / 'legacy.md').read_text(encoding='utf-8')
            self.assertIn("## child/sample.py", document)

    def test_cli_segment_positive_overrides_yaml(self):
        with TemporaryDirectory() as temp_dir:
            working_directory = Path(temp_dir)
            target = working_directory / 'source'
            child = target / 'child'
            child.mkdir(parents=True)
            (child / 'sample.py').write_text('class Sample: pass\n', encoding='utf-8')
            config_path = working_directory / 'config.yaml'
            config_path.write_text(
                yaml.safe_dump({'segment': 0, 'segment_dir': 'generated'}),
                encoding='utf-8',
            )

            result = self._run_cli(
                target,
                working_directory,
                '--config',
                str(config_path),
                '--segment=1', '--file',
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((working_directory / 'generated' / 'child.txt').is_file())
            self.assertTrue((working_directory / '.tskel.txt').is_file())
            index = (working_directory / '.tskel.txt').read_text(encoding='utf-8')
            self.assertIn('[child.txt](generated/child.txt)', index)
            self.assertIn('Output files: 2 files', result.stdout)

    def test_print_keeps_single_document_with_segment_configured(self):
        with TemporaryDirectory() as temp_dir:
            working_directory = Path(temp_dir)
            target = working_directory / 'source'
            child = target / 'child'
            child.mkdir(parents=True)
            (target / 'root.py').write_text('class Root: pass\n', encoding='utf-8')
            (child / 'sample.py').write_text('class Sample: pass\n', encoding='utf-8')
            config_path = working_directory / 'config.yaml'
            config_path.write_text(
                yaml.safe_dump({'segment': 1, 'segment_dir': 'generated'}),
                encoding='utf-8',
            )

            result = self._run_cli(
                target,
                working_directory,
                '--config',
                str(config_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('## root.py', result.stdout)
            self.assertIn("## child/sample.py", result.stdout)
            self.assertFalse((working_directory / 'generated').exists())

    def test_segment_directory_defaults_to_dot_tskel(self):
        with TemporaryDirectory() as temp_dir:
            working_directory = Path(temp_dir)
            target = working_directory / 'source'
            child = target / 'child'
            child.mkdir(parents=True)
            (child / 'sample.py').write_text('class Sample: pass\n', encoding='utf-8')
            result = self._run_cli(target, working_directory, '--segment', '--file')

            index_path = working_directory / '.tskel.txt'
            partition_path = working_directory / '.tskel' / 'child.txt'
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(index_path.is_file())
            self.assertTrue(partition_path.is_file())
            self.assertIn('[child.txt](.tskel/child.txt)\n  Sample', index_path.read_text(encoding='utf-8'))
            self.assertIn('Partition directory: .tskel/', result.stdout)
            self.assertIn('Output files: 2 files', result.stdout)

    def test_segment_single_file_target_keeps_configured_index_path(self):
        with TemporaryDirectory() as temp_dir:
            working_directory = Path(temp_dir)
            source = working_directory / 'sample.py'
            source.write_text('class Sample: pass\n', encoding='utf-8')
            config_path = working_directory / 'config.yaml'
            config_path.write_text(
                yaml.safe_dump({'file': 'configured/index.md', 'segment': 3}),
                encoding='utf-8',
            )

            result = self._run_cli(source, working_directory, '--config', str(config_path))

            index_path = working_directory / 'configured' / 'index.md'
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(index_path.is_file())
            root_path = working_directory / '.tskel' / '_root.txt'
            self.assertTrue(root_path.is_file())
            document = index_path.read_text(encoding='utf-8')
            self.assertIn('[_root.txt](../.tskel/_root.txt)\n  Sample', document)
            self.assertNotIn('## sample.py', document)
            self.assertNotIn('class Sample:', document)
            self.assertIn('class Sample:', root_path.read_text(encoding='utf-8'))
            self.assertIn('Output files: 2 files', result.stdout)

    def test_segment_rejects_path_collisions_before_writing(self):
        cases = [
            (1, ('alpha',)),
            (2, ('alpha',)),
            (2, ('alpha.txt', 'beta')),
            (1, ('_root',)),
            (2, ('_root.txt', 'beta')),
        ]
        for segment, directory_parts in cases:
            with self.subTest(segment=segment, directory_parts=directory_parts), TemporaryDirectory() as temp_dir:
                working_directory = Path(temp_dir)
                target = working_directory / 'source'
                source_directory = target.joinpath(*directory_parts)
                source_directory.mkdir(parents=True)
                (source_directory / 'sample.py').write_text(
                    'class Sample: pass\n',
                    encoding='utf-8',
                )
                (target / 'root.py').write_text('class Root: pass\n', encoding='utf-8')
                config_path = working_directory / 'config.yaml'
                config_path.write_text(
                    yaml.safe_dump({
                        'file': 'generated/alpha.txt',
                        'segment': segment,
                        'segment_dir': 'generated',
                    }),
                    encoding='utf-8',
                )

                result = self._run_cli(target, working_directory, '--config', str(config_path))

                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Segment output', result.stderr)
                self.assertFalse((working_directory / 'generated').exists())

    def test_segment_applies_filters_before_creating_partitions(self):
        with TemporaryDirectory() as temp_dir:
            working_directory = Path(temp_dir)
            target = working_directory / 'source'
            alpha = target / 'alpha'
            beta = target / 'beta'
            alpha.mkdir(parents=True)
            beta.mkdir()
            (alpha / 'keep.py').write_text('class Kept: pass\n', encoding='utf-8')
            (alpha / 'skip.py').write_text('class Skipped: pass\n', encoding='utf-8')
            (beta / 'skip.py').write_text('class AlsoSkipped: pass\n', encoding='utf-8')
            config_path = working_directory / 'config.yaml'
            config_path.write_text(
                yaml.safe_dump({
                    'segment': 1,
                    'segment_dir': 'generated',
                    'filters': [r'^alpha/keep\.py$'],
                }),
                encoding='utf-8',
            )

            result = self._run_cli(target, working_directory, '--config', str(config_path), '--file')

            output_root = working_directory / 'generated'
            index = (working_directory / '.tskel.txt').read_text(encoding='utf-8')
            alpha_document = (output_root / 'alpha.txt').read_text(encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((output_root / 'beta.txt').exists())
            self.assertIn('[alpha.txt](generated/alpha.txt)\n  Kept', index)
            self.assertNotIn('Skipped', index)
            self.assertNotIn('beta.txt', index)
            self.assertIn('keep.py', alpha_document)
            self.assertNotIn('skip.py', alpha_document)

    def test_segment_cli_argument_accepts_five_and_rejects_invalid_values(self):
        parser = cli._build_arg_parser()

        self.assertEqual(parser.parse_args(['--segment']).segment, 1)
        self.assertEqual(parser.parse_args(['--segment', '2']).segment, 2)
        self.assertEqual(parser.parse_args(['--segment=5']).segment, 5)
        for value in ('-1', '6', 'invalid'):
            with self.subTest(value=value), self.assertRaises(SystemExit):
                parser.parse_args([f'--segment={value}'])

    def test_target_error_is_written_to_standard_error(self):
        with TemporaryDirectory() as temp_dir:
            missing_path = Path(temp_dir) / 'missing.py'

            result = self._run_cli(missing_path, Path(temp_dir))

            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')
            self.assertIn('Error:', result.stderr)

    def test_lang_override_takes_priority_over_yaml_and_file_suffix(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            header = root / 'service.h'
            header.write_text(
                'class HeaderService : public Base {\n'
                'public:\n'
                '    void execute(int code);\n'
                '};\n',
                encoding='utf-8',
            )
            ts_with_jsx = root / 'view.ts'
            ts_with_jsx.write_text(
                'export class View {\n'
                '  render(): JSX.Element { return <div>ok</div>; }\n'
                '}\n',
                encoding='utf-8',
            )
            config_path = root / 'tskel.yaml'
            config_path.write_text(yaml.safe_dump({'lang': 'c', 'file': False}), encoding='utf-8')

            cpp_result = self._run_cli(header, root, '--config', str(config_path), '--lang', 'cpp')
            tsx_result = self._run_cli(ts_with_jsx, root, '--lang', 'tsx')

        self.assertEqual(cpp_result.returncode, 0, cpp_result.stderr)
        self.assertIn('class HeaderService(Base):', cpp_result.stdout)
        self.assertIn('  [public] execute(int code): void', cpp_result.stdout)
        self.assertEqual(tsx_result.returncode, 0, tsx_result.stderr)
        self.assertIn('class View:', tsx_result.stdout)
        self.assertIn(' [public] render(): JSX.Element', tsx_result.stdout)

    @staticmethod
    def _run_cli(source_path: Path, cwd: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        current_pythonpath = environment.get('PYTHONPATH')
        pythonpath_entries = [str(SRC_ROOT)]
        if current_pythonpath:
            pythonpath_entries.append(current_pythonpath)
        environment['PYTHONPATH'] = os.pathsep.join(pythonpath_entries)
        return subprocess.run(
            [sys.executable, '-m', CLI_MODULE, '--style', 'simple', str(source_path), *arguments],
            cwd=cwd,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )


if __name__ == '__main__':
    unittest.main()
