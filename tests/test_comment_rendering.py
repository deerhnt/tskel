# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tskel import ContextGenerator
from tskel.language_handlers import JavaScriptHandler, PhpHandler, PythonHandler


class TestCommentRendering(unittest.TestCase):
    def test_one_or_two_comment_lines_use_line_comment_format(self):
        source = """# File comment line one
# File comment line two
def greet():
    pass

class Calculator:
    # Method comment
    def add(self, left: int, right: int) -> int:
        return left + right
"""
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'comments.py'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [PythonHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn(
            '// File comment line one\n'
            '// File comment line two\n'
            'greet()\n\nclass Calculator:',
            output,
        )
        self.assertIn(
            '  // Method comment\n'
            '  [public] add(self, left: int, right: int) -> int',
            output,
        )
        self.assertNotIn('[comment]', output)

    def test_three_or_more_comment_lines_use_block_comment_format(self):
        source = """# Class comment line one
# Class comment line two
# Class comment line three
class Calculator:
    pass
"""
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'comments.py'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [PythonHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn(
            '/*\n'
            '  Class comment line one\n'
            '  Class comment line two\n'
            '  Class comment line three\n'
            '*/\n'
            'class Calculator:',
            output,
        )
        self.assertNotIn('[comment]', output)

    def test_each_comment_block_is_rendered_once(self):
        source = """/*
First comment line one
First comment line two
First comment line three
*/
function first() {}

/*
Second comment line one
Second comment line two
Second comment line three
*/
function second() {}
"""
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'comments.js'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [JavaScriptHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertEqual(output.count('/*'), 2)
        self.assertIn('First comment line one', output)
        self.assertIn('Second comment line one', output)

    def test_class_methods_are_separated_by_one_blank_line(self):
        source = '''class Calculator {
    add(left, right) {
        return left + right;
    }

    multiply(left, right) {
        return left * right;
    }
}
'''
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'calculator.js'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator([JavaScriptHandler()], style="simple").generate([str(source_path)])

        self.assertIn(
            ' [public] add(left, right)\n\n'
            ' [public] multiply(left, right)',
            output,
        )

    def test_member_line_comment_aligns_with_method_signature(self):
        source = '''<?php
class Calculator {
    /** Multiply two numbers. */
    public function multiply(int $left, int $right): int {
        return $left * $right;
    }
}
'''
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'calculator.php'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [PhpHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn(
            '  // Multiply two numbers.\n'
            '  [public] multiply(int $left, int $right): int',
            output,
        )

    def test_member_block_comment_indents_text_inside_delimiters(self):
        source = '''function add(a, b) {}

class Calculator {
    /**
     * @param {number} a
     * @param {number} b
     * @returns {number}
     */
    add(a, b) { return a + b; }
}
'''
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'calculator.js'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [JavaScriptHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn(
            '  /*\n'
            '    @param {number} a\n'
            '    @param {number} b\n'
            '    @returns {number}\n'
            '  */\n'
            ' [public] add(a: number, b: number): number',
            output,
        )