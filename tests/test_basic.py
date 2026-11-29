# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

"""Unit tests for tree-sitter context generator.

Usage:
    python tests/test_basic.py
"""

# Add the src directory to sys.path for source-tree test execution.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src'))

from tskel import (
    ContextGenerator,
    PythonHandler,
    JavaScriptHandler,
    PhpHandler,
    JavaHandler,
    TypeScriptHandler,
    HtmlHandler,
    CssHandler,
)


class TestTskel(unittest.TestCase):
    def setUp(self):
        self.generator = ContextGenerator([
            PythonHandler(),
            JavaScriptHandler(),
            PhpHandler(),
            JavaHandler(),
            TypeScriptHandler(),
            HtmlHandler(),
            CssHandler(),
        ], style="simple")

    def test_html_and_css_have_no_definitions(self):
        cases = (
            ('test.html', b'<html><body><h1>Hello</h1></body></html>'),
            ('test.css', b'body { color: red; }'),
        )
        with TemporaryDirectory() as temp_dir:
            for filename, source in cases:
                with self.subTest(filename=filename):
                    path = Path(temp_dir) / filename
                    path.write_bytes(source)

                    output = self.generator.generate([str(path)])

                    self.assertIn(f'## {filename}', output)
                    self.assertIn('(no definitions found)', output)

    def test_python_extraction(self):
        source = b"""
def greet(name: str) -> None:
    pass

class Calculator:
    def add(self, a: int, b: int) -> int:
        return a + b
"""
        with open("test.py", "wb") as f:
            f.write(source)
        
        output = self.generator.generate(["test.py"])
        os.remove("test.py")
        
        self.assertIn("greet(name: str) -> None", output)
        self.assertIn("class Calculator:", output)
        self.assertIn("[public] add(self, a: int, b: int) -> int", output)

    def test_javascript_extraction(self):
        source = b"""
/**
 * @param {string} name
 * @returns {void}
 */
function greet(name) {}

class Calculator {
    /**
     * @param {number} a
     * @param {number} b
     * @returns {number}
     */
    add(a, b) { return a + b; }
}
"""
        with open("test.js", "wb") as f:
            f.write(source)
        
        output = self.generator.generate(["test.js"])
        os.remove("test.js")
        
        self.assertIn("greet(name: string): void", output)
        self.assertIn("class Calculator:", output)
        self.assertIn("[public] add(a: number, b: number): number", output)

    def test_java_extraction(self):
        source = b"""
public class Test {
    public int multiply(int a, int b) {
        return a * b;
    }
}
"""
        with open("Test.java", "wb") as f:
            f.write(source)
        
        output = self.generator.generate(["Test.java"])
        os.remove("Test.java")
        
        self.assertIn("class Test:", output)
        self.assertIn("[public] multiply(int a, int b): int", output)

    def test_typescript_extraction(self):
        source = b"""
function sum(a: number, b: number): number {
    return a + b;
}
"""
        with open("test.ts", "wb") as f:
            f.write(source)
        
        output = self.generator.generate(["test.ts"])
        os.remove("test.ts")
        
        self.assertIn("sum(a: number, b: number): number", output)

if __name__ == "__main__":
    unittest.main()
