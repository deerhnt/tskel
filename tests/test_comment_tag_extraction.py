import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tskel import PythonHandler
from tskel.file_processor import FileProcessor
from tskel.find_rules import CommentTagExtractor
from tskel.language_handlers import (
    CssHandler,
    HtmlHandler,
    JavaHandler,
    JavaScriptHandler,
    LanguageHandler,
    PhpHandler,
    TypeScriptHandler,
)
from tskel.source_nodes import SourceLineReader, SourceNodeKind, SourceNodeSearch


class TestCommentTagExtraction(unittest.TestCase):
    def test_extracts_supported_tags_and_spacing_variants(self):
        source = (
            '# TODO: Fix the edge case.\n'
            '# FIXME : Handle the empty input.\n'
            '# REVIEW: Confirm the behavior.\n'
            '# HACK: Remove the workaround.\n'
            '# XXX: Replace the placeholder.\n'
            '# NOTE: Keep the compatibility check.\n'
            '# Todo: Mixed case is accepted with a colon.\n'
            '# TODO : Whitespace before the colon is accepted.\n'
            '# TODO Whitespace separator requires uppercase.\n'
            '# Todo Whitespace separator with mixed case is ignored.\n'
            'print("inline # TODO: is ignored")\n'
        )

        self.assertEqual(
            self._extract_tags(source.encode('utf-8'), PythonHandler(), CommentTagExtractor()),
            [
                'L1 - TODO: Fix the edge case.',
                'L2 - FIXME: Handle the empty input.',
                'L3 - REVIEW: Confirm the behavior.',
                'L4 - HACK: Remove the workaround.',
                'L5 - XXX: Replace the placeholder.',
                'L6 - NOTE: Keep the compatibility check.',
                'L7 - Todo: Mixed case is accepted with a colon.',
                'L8 - TODO: Whitespace before the colon is accepted.',
                'L9 - TODO: Whitespace separator requires uppercase.',
            ],
        )

    def test_includes_line_numbers_by_default(self):
        source = b'# TODO: Fix the edge case.\n'

        self.assertEqual(
            self._extract_tags(source, PythonHandler(), CommentTagExtractor()),
            ['L1 - TODO: Fix the edge case.'],
        )

    def test_can_omit_line_numbers_without_disabling_tags(self):
        self.assertEqual(
            self._extract_tags(
                b'# TODO: Fix the edge case.\n', PythonHandler(),
                CommentTagExtractor(disable_lines=True),
            ),
            ['TODO: Fix the edge case.'],
        )

    def test_extracts_inline_tags_in_registered_languages(self):
        from tskel.language_handlers import (
            CHandler,
            CppHandler,
            CSharpHandler,
            ElixirHandler,
            GoHandler,
            KotlinHandler,
            LuaHandler,
            RubyHandler,
            RustHandler,
            ScalaHandler,
            SwiftHandler,
            TsxHandler,
        )

        cases = [
            (PythonHandler(), b'value = "# TODO: string" # TODO: actual\r\n'),
            (JavaScriptHandler(), b'const value = "// TODO: string"; // TODO: actual\n'),
            (TypeScriptHandler(), b'const value: string = "// TODO: string"; // TODO: actual\n'),
            (TsxHandler(), b'const view = <div>{"// TODO: string"}</div>; // TODO: actual\n'),
            (JavaHandler(), b'class T {} // TODO: actual\n'),
            (PhpHandler(), b'<?php $value = "// TODO: string"; // TODO: actual\n'),
            (CssHandler(), b'.item { color: red; } /* TODO: actual */'),
            (HtmlHandler(), b'<div>text</div><!-- TODO: actual -->'),
            (CHandler(), b'int x = 1; // TODO: actual\n'),
            (CppHandler(), b'int x = 1; // TODO: actual\n'),
            (CSharpHandler(), b'class T {} // TODO: actual\n'),
            (ElixirHandler(), b'x = "# TODO: string" # TODO: actual\n'),
            (GoHandler(), b'package main // TODO: actual\n'),
            (KotlinHandler(), b'val x = "// TODO: string" // TODO: actual\n'),
            (LuaHandler(), b'local x = "-- TODO: string" -- TODO: actual\n'),
            (RubyHandler(), b'x = "# TODO: string" # TODO: actual\n'),
            (RustHandler(), b'fn main() {} // TODO: actual\n'),
            (ScalaHandler(), b'object T {} // TODO: actual\n'),
            (SwiftHandler(), b'let x = "// TODO: string" // TODO: actual\n'),
        ]
        for handler, source in cases:
            with self.subTest(language=handler.extension):
                tags = self._extract_tags(source, handler, CommentTagExtractor())
                self.assertEqual(len(tags), 1)
                self.assertTrue(tags[0].startswith('L1 - TODO: actual'))
                self.assertNotIn('string', tags[0])

    def test_extracts_tags_from_python_scope_docstrings(self):
        source = (
            b'"""# TODO: module docstring\n'
            b'```python\n# TODO: fenced example\n```\n"""\n'
            b'class Example:\n'
            b'    """# FIXME: class docstring"""\n'
            b'    def method(self):\n'
            b'        """# HACK: method docstring"""\n'
            b'        value = """# TODO: ordinary string"""\n'
        )
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'source.py'
            source_path.write_bytes(source)
            tags = FileProcessor(PythonHandler()).process(str(source_path)).comment_tags
        self.assertEqual(
            tags,
            [
                'L1 - TODO: module docstring',
                'L3 - TODO: fenced example',
                'L7 - FIXME: class docstring',
                'L9 - HACK: method docstring',
            ],
        )

    def test_module_docstring_tag_uses_the_selected_node_stream(self):
        handler = PythonHandler()
        annotator = CommentTagExtractor()
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'source.py'
            source_path.write_text('"""# TODO: module docstring"""\n', encoding='utf-8')
            with patch.object(
                annotator,
                'search_node',
                wraps=annotator.search_node,
            ) as search_node:
                result = FileProcessor(handler, annotator=annotator).process(str(source_path))

        docstring_calls = [
            call for call in search_node.call_args_list
            if call.args[1] is SourceNodeKind.COMMENT
        ]
        self.assertEqual(len(docstring_calls), 1)
        docstring_node = docstring_calls[0].args[0]
        self.assertTrue(
            docstring_node.type == 'string_content'
        )
        self.assertEqual(result.comment_tags, ['L1 - TODO: module docstring'])

    def test_excludes_non_docstring_string_tags(self):
        source = b'value = """# TODO: ordinary string"""\n# TODO: actual\n'
        self.assertEqual(
            self._extract_tags(source, PythonHandler(), CommentTagExtractor()),
            ['L2 - TODO: actual'],
        )

    def test_disabled_tags_return_no_results(self):
        self.assertEqual(
            self._extract_tags(b'# TODO: hidden', PythonHandler(), CommentTagExtractor(enabled=False)),
            [],
        )

    def _extract_tags(
        self, source: bytes, handler: LanguageHandler, extractor: CommentTagExtractor,
    ) -> list[str]:
        root = handler.get_parser().parse(source).root_node
        SourceNodeSearch(handler, (extractor,)).search(
            root,
            SourceLineReader(source),
            root.has_error,
        )
        return extractor.get_results()
