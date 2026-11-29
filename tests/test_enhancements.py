import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tskel import ContextGenerator, PythonHandler
from tskel.file_processor import FileCollector


class TestGitignoreDiscovery(unittest.TestCase):
    def test_regex_excludes_a_path_with_slash_separators(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            nested = root / 'abc'
            nested.mkdir()
            excluded_path = nested / 'xyz.py'
            visible_path = nested / 'visible.py'
            excluded_path.write_text('class Excluded: pass\n', encoding='utf-8')
            visible_path.write_text('class Visible: pass\n', encoding='utf-8')

            files = FileCollector(
                [PythonHandler()],
                exclude_regex=[r'^abc/xyz\.py$'],
            ).collect([str(root)])

        self.assertNotIn(str(excluded_path), files)
        self.assertIn(str(visible_path), files)

    def test_root_and_nested_gitignore_rules_are_applied(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / '.gitignore').write_text(
                'ignored.py\nignored_dir/\nnested/ignored.py\n',
                encoding='utf-8',
            )
            (root / 'visible.py').write_text('class Visible: pass\n', encoding='utf-8')
            (root / 'ignored.py').write_text('class Ignored: pass\n', encoding='utf-8')
            ignored_directory = root / 'ignored_dir'
            ignored_directory.mkdir()
            (ignored_directory / 'inside.py').write_text(
                'class InsideIgnored: pass\n',
                encoding='utf-8',
            )
            nested = root / 'nested'
            nested.mkdir()
            (nested / '.gitignore').write_text(
                'local.py\n!kept.py\n',
                encoding='utf-8',
            )
            (nested / 'ignored.py').write_text('class NestedIgnored: pass\n', encoding='utf-8')
            (nested / 'local.py').write_text('class LocalIgnored: pass\n', encoding='utf-8')
            (nested / 'kept.py').write_text('class Kept: pass\n', encoding='utf-8')

            output = ContextGenerator([PythonHandler()]).generate([str(root)])

        self.assertIn('visible.py', output)
        self.assertIn('kept.py', output)
        self.assertNotIn('ignored.py', output)
        self.assertNotIn('inside.py', output)
        self.assertNotIn('local.py', output)
        self.assertNotIn('.gitignore', output)

    def test_disable_gitignore_keeps_ignored_source_files(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / '.gitignore').write_text('ignored.py\n', encoding='utf-8')
            (root / 'ignored.py').write_text('class Ignored: pass\n', encoding='utf-8')

            output = ContextGenerator(
                [PythonHandler()],
                disable_gitignore=True,
            ).generate([str(root)])

        self.assertIn('ignored.py', output)

    def test_explicit_source_file_ignores_gitignore_rules(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / '.gitignore').write_text('ignored.py\n', encoding='utf-8')
            source_path = root / 'ignored.py'
            source_path.write_text('class Explicit: pass\n', encoding='utf-8')

            output = ContextGenerator([PythonHandler()]).generate([str(source_path)])

        self.assertIn('class Explicit:', output)


if __name__ == '__main__':
    unittest.main()
