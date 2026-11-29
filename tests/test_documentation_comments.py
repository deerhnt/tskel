# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tskel import AstWalker, ContextGenerator
from tskel.language_handlers import JavaScriptHandler, PhpHandler, PythonHandler


class TestDocumentationComments(unittest.TestCase):
    def test_documentation_fallback_checks_comment_scope_once(self):
        handler = PythonHandler()
        source = b'def run():\n    pass\n'
        root = handler.get_parser().parse(source).root_node
        function_node = next(
            child for child in root.children
            if child.type == 'function_definition'
        )
        walker = AstWalker(handler, style="simple", include_comments=True)

        with patch.object(
            walker,
            '_should_include_comments',
            wraps=walker._should_include_comments,
        ) as should_include:
            lines = walker._comments(function_node, source, 0)

        self.assertEqual(lines, [])
        self.assertEqual(should_include.call_count, 1)

    def test_python_leading_comments_are_rendered_before_definitions(self):
        source = """# Calculator documentation
class Calculator:
    # Add two numbers
    def add(self, left: int, right: int) -> int:
        return left + right
"""
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'calculator.py'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [PythonHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn('// Calculator documentation\nclass Calculator:', output)
        self.assertIn(
            '  // Add two numbers\n'
            '  [public] add(self, left: int, right: int) -> int',
            output,
        )

    def test_method_comment_is_rendered_when_it_is_first_comment_block(self):
        source = """class Calculator:
    # Add two numbers
    def add(self, left: int, right: int) -> int:
        return left + right
"""
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'calculator.py'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [PythonHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn(
            '  // Add two numbers\n'
            '  [public] add(self, left: int, right: int) -> int',
            output,
        )

    def test_python_docstrings_are_rendered_for_classes_and_methods(self):
        source = '''class Calculator:
    """Calculator class documentation."""

    def add(self, left: int, right: int) -> int:
        """Add two numbers."""
        return left + right
'''
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'calculator.py'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [PythonHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn(
            '// Calculator class documentation.\nclass Calculator:',
            output,
        )
        self.assertIn(
            '  // Add two numbers.\n'
            '  [public] add(self, left: int, right: int) -> int',
            output,
        )

    def test_php_comments_are_rendered_for_classes_and_methods(self):
        source = '''<?php
/** Calculator class documentation. */
class Calculator {
    /** Add two numbers. */
    public function add(int $left, int $right): int {
        return $left + $right;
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
            '// Calculator class documentation.\nclass Calculator:',
            output,
        )
        self.assertIn(
            '  // Add two numbers.\n'
            '  [public] add(int $left, int $right): int',
            output,
        )

    def test_javascript_jsdoc_is_rendered_by_the_shared_comment_pipeline(self):
        source = """/**
 * Greets a user.
 */
function greet(name) {}
"""
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'greet.js'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [JavaScriptHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn('// Greets a user.\ngreet(name)', output)

    def test_elixir_moduledoc_and_doc_attributes_are_rendered_as_comments(self):
        from tskel.language_handlers import ElixirHandler

        source = '''defmodule MyApp.Greeter do
  @moduledoc "Greeter module documentation."

  @doc "Greets a user by name."
  def greet(name) do
    name
  end
end
'''
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'greeter.ex'
            source_path.write_text(source, encoding='utf-8')

            output = ContextGenerator(
                [ElixirHandler()], style="simple",
                include_comments=True,
            ).generate([str(source_path)])

        self.assertIn('// Greeter module documentation.\nmodule MyApp.Greeter:', output)
        self.assertIn('  // Greets a user by name.\n  [public] greet(name)', output)