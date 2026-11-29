# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
import unittest
from pathlib import Path

from tskel import (
    ContextGenerator,
    FileProcessor,
    JavaHandler,
    JavaScriptHandler,
    PhpHandler,
    PythonHandler,
    TypeScriptHandler,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_ROOT = PROJECT_ROOT / 'examples' / 'basic'


class TestRepositorySamples(unittest.TestCase):
    def test_sample_directory_contains_supported_sources(self):
        self.assertTrue(SAMPLES_ROOT.is_dir())
        self.assertEqual(
            sorted(path.name for path in SAMPLES_ROOT.glob('*.py')),
            ['sample.py'],
        )
        self.assertEqual(
            sorted(path.name for path in SAMPLES_ROOT.glob('*.js')),
            ['sample.js'],
        )
        self.assertEqual(
            sorted(path.name for path in SAMPLES_ROOT.glob('*.php')),
            ['sample.php'],
        )
        self.assertEqual(
            sorted(path.name for path in SAMPLES_ROOT.glob('*.java')),
            ['sample.java'],
        )
        self.assertEqual(
            sorted(path.name for path in SAMPLES_ROOT.glob('*.ts')),
            ['sample.ts'],
        )

    def test_sample_sources_are_discovered_and_reported_as_aggregates(self):
        result = ContextGenerator(
            [PythonHandler(), JavaScriptHandler(), PhpHandler(), JavaHandler(), TypeScriptHandler()], style="simple",
            include_comments=True,
        ).generate_with_report([str(SAMPLES_ROOT)])

        self.assertEqual(result.processed_file_count, 5)
        self.assertCountEqual(result.class_names, ['Calculator', 'Basic', 'Base', 'RetryPolicy'])
        self.assertIn('## sample.js', result.document)
        self.assertIn('## sample.java', result.document)
        self.assertIn('## sample.php', result.document)
        self.assertIn('## sample.py [entry]', result.document)
        self.assertIn('## sample.ts', result.document)
        self.assertIn('const MAX_RETRIES', result.document)
        self.assertIn('const MAX_RETRIES: Final[int]', result.document)
        self.assertIn('const int MAX_RETRIES', result.document)
        self.assertIn('const MAX_RETRIES: number', result.document)
        self.assertIn('__init__(self, repo: Repository, logger: Logger)', result.document)
        self.assertIn('constructor(repo: Repository, logger: Logger)', result.document)
        self.assertIn('__construct(Repository $repo, Logger $logger)', result.document)
        self.assertIn('RetryPolicy(Repository repo, Logger logger)', result.document)
        self.assertNotIn('const calc', result.document)
        self.assertNotIn('const result', result.document)
        self.assertNotIn('sample_context.md', result.document)
        sample_sources = [
            path
            for extension in ('.js', '.java', '.php', '.py', '.ts')
            for path in SAMPLES_ROOT.glob(f'*{extension}')
        ]
        total_size = sum(path.stat().st_size for path in sample_sources)
        self.assertEqual(
            result.report.splitlines(),
            [f'Source files: 5 files / {total_size / 1024:.2f} KB'],
        )

    def test_sample_comments_and_existing_language_extraction_are_preserved(self):
        output = ContextGenerator(
            [PythonHandler(), JavaScriptHandler(), PhpHandler(), JavaHandler(), TypeScriptHandler()], style="simple",
            include_comments=True,
        ).generate([str(SAMPLES_ROOT)])

        self.assertIn(
            '/*\n'
            '  Sample JavaScript module for tree-sitter parsing.\n'
            '  @param {string} name\n'
            '  @returns {void}\n'
            '*/',
            output,
        )
        self.assertIn(
            '  /*\n'
            '    @param {number} a\n'
            '    @param {number} b\n'
            '    @returns {number}\n'
            '  */',
            output,
        )
        self.assertIn('// Sample PHP module for tree-sitter parsing.', output)
        self.assertIn('// Basic class\nclass Basic:', output)
        self.assertIn('// Simple calculator class\nclass Calculator(Basic):', output)
        self.assertIn(
            '// Add two numbers.\n'
            '  [public, static] add(int $a, int $b): int',
            output,
        )
        self.assertIn(
            '// Multiply two numbers.\n'
            '  [public] multiply(int $a, int $b): int',
            output,
        )
        self.assertIn('greet(name: str) -> None', output)
        self.assertIn('greet(string $name): void', output)
        self.assertIn(
            '/*\n'
            '  Print greeting message.\n'
            '  @audit: track greeting output\n'
            '  after formatting the recipient.\n'
            '*/\n'
            'greet(name: str) -> None',
            output,
        )
        self.assertIn('// Add two numbers.\n  [public, static] add', output)

    def test_python_sample_has_entry_point_and_classes(self):
        result = FileProcessor(PythonHandler(), style="simple").process(str(SAMPLES_ROOT / 'sample.py'))

        self.assertTrue(result.is_entry)
        self.assertEqual(result.class_names, ['Base', 'Calculator'])
        self.assertGreater(result.size_bytes, 0)
        self.assertTrue(result.structure_lines)

    def test_comment_tag_block_includes_line_numbers_by_default(self):
        output = ContextGenerator([PythonHandler()], style="simple").generate([str(SAMPLES_ROOT / 'sample.py')])

        self.assertIn('### Comment Tags', output)
        self.assertIn('L4 - TODO: This todo test.', output)
        self.assertIn('L7 - TODO: This todo test.', output)

    def test_python_property_signature_omits_public_visibility(self):
        output = ContextGenerator([PythonHandler()], style="simple").generate([str(SAMPLES_ROOT / 'sample.py')])

        self.assertIn('  [property] repository(self) -> Repository', output)


if __name__ == '__main__':
    unittest.main()
