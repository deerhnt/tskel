from collections import Counter
from collections.abc import Iterator
import inspect
from pathlib import Path
import re
import unittest
from unittest.mock import Mock, call, patch

from tree_sitter import Node

from tskel.find_rules import CommentTagExtractor, FindRule, FindRuleExtractor, FindTarget
from tskel.language_handlers import (
	CssHandler,
	HtmlHandler,
	JavaHandler,
	JavaScriptHandler,
	LanguageHandler,
	PhpHandler,
	PythonHandler,
	TypeScriptHandler,
)
from tskel.source_nodes import (
	AbstractNodeSearcher,
	SourceLineReader,
	SourceNodeKind,
	SourceNodeSearch,
)


class RecordingNodeSearcher(AbstractNodeSearcher):
	def __init__(self) -> None:
		self.nodes: list[tuple[Node, SourceNodeKind]] = []

	@property
	def enabled(self) -> bool:
		return True

	def begin_search(self, has_error: bool) -> None:
		self.nodes.clear()

	def search_node(
		self,
		node: Node,
		node_kind: SourceNodeKind,
		reader: SourceLineReader,
	) -> None:
		self.nodes.append((node, node_kind))

# Run from the tskel project root:
#   python -m pytest tests/test_tree_sitter_analysis.py -q -s
#   python -m pytest tests/test_tree_sitter_analysis.py -q
# The -s option displays the print diagnostics; without it, pytest captures them.
class TestTreeSitterNodeAnalysis(unittest.TestCase):
	"""Analyzes real selected nodes and validates per-node search boundaries."""

	def test_node_searcher_contract_is_abstract(self):
		self.assertTrue(inspect.isabstract(AbstractNodeSearcher))

	def test_python_comment_node_type_is_comment(self):
		handler = PythonHandler()
		self.assertIs(type(handler.comment_node_types), set)
		self.assertEqual(handler.comment_node_types, {'comment'})
		root = handler.get_parser().parse(b'# note\nvalue = 1\n').root_node
		comments = [node for node in self._walk_nodes(root) if node.type in handler.comment_node_types]
		self.assertEqual(len(comments), 1)

	def test_docstring_content_uses_shared_handler_api(self):
		handler = PythonHandler()
		source = b'"""# TODO: module docstring"""\n'
		root = handler.get_parser().parse(source).root_node
		node = handler.get_docstring_content_node(root)
		self.assertIsNotNone(node)
		self.assertEqual(source[node.start_byte:node.end_byte], b'# TODO: module docstring')

	def test_module_docstring_is_selected_as_comment_node(self):
		handler = PythonHandler()
		source = b'"""# TODO: module docstring"""\n'
		root = handler.get_parser().parse(source).root_node
		extractor = FindRuleExtractor((
			FindRule('comment', 'Comment', re.compile('TODO'), FindTarget.COMMENT),
			FindRule('non_comment', 'Non-comment', re.compile('TODO'), FindTarget.NON_COMMENT),
		))
		SourceNodeSearch(handler, (extractor,)).search(
			root, SourceLineReader(source), root.has_error
		)
		comment_result, non_comment_result = extractor.get_results()

		self.assertEqual(comment_result.matches[0].text, 'TODO')
		self.assertEqual(non_comment_result.matches, ())

	def test_docstrings_are_selected_for_each_scope(self):
		handler = PythonHandler()
		source = (
			b'"""module docs"""\n'
			b'class Example:\n'
			b'    """class docs"""\n'
			b'    def method(self):\n'
			b'        """method docs"""\n'
			b'        value = """ordinary string"""\n'
		)
		root = handler.get_parser().parse(source).root_node
		recorder = RecordingNodeSearcher()
		SourceNodeSearch(handler, (recorder,)).search(
			root, SourceLineReader(source), root.has_error
		)
		docstring_texts = [
			source[node.start_byte:node.end_byte]
			for node, node_kind in recorder.nodes
			if node_kind is SourceNodeKind.COMMENT
		]

		self.assertEqual(
			docstring_texts,
			[b'module docs', b'class docs', b'method docs'],
		)

	def test_interpolated_code_expressions_remain_searchable(self):
		cases: list[tuple[LanguageHandler, bytes]] = [
			(PythonHandler(), b'value = f"plain {token}"\n'),
			(JavaScriptHandler(), b'const value = `plain ${token}`;\n'),
			(TypeScriptHandler(), b'const value: string = `plain ${token}`;\n'),
			(PhpHandler(), b'<?php $value = "plain $token";\n'),
		]
		for handler, source in cases:
			with self.subTest(language=handler.extension):
				root = handler.get_parser().parse(source).root_node
				self.assertFalse(root.has_error)
				extractor = FindRuleExtractor((
					FindRule('embedded', 'Embedded', re.compile('token'), FindTarget.NON_COMMENT),
					FindRule('literal', 'Literal', re.compile('plain'), FindTarget.NON_COMMENT),
				))
				SourceNodeSearch(handler, (extractor,)).search(
					root, SourceLineReader(source), root.has_error
				)
				embedded_result, literal_result = extractor.get_results()
				self.assertEqual(len(embedded_result.matches), 1)
				self.assertEqual(len(literal_result.matches), 1)

	def test_python_docstring_fences_do_not_create_comment_nodes(self):
		handler = PythonHandler()
		source = (
			b'example = """markdown:\n'
			b'```python\n'
			b'# TODO: inside the fenced example\n'
			b'```\n'
			b'"""\n'
			b'# TODO: actual comment\n'
		)
		root = handler.get_parser().parse(source).root_node
		self.assertFalse(root.has_error)
		recorder = RecordingNodeSearcher()
		extractor = CommentTagExtractor()
		SourceNodeSearch(handler, (recorder, extractor)).search(
			root, SourceLineReader(source), root.has_error
		)
		self.assertEqual(sum(kind is SourceNodeKind.COMMENT for _, kind in recorder.nodes), 1)
		self.assertTrue(any(kind is SourceNodeKind.NON_COMMENT for _, kind in recorder.nodes))
		self.assertEqual(
			extractor.get_results(),
			['L6 - TODO: actual comment'],
		)

	def test_language_node_types_use_mutable_sets(self):
		handlers: list[LanguageHandler] = [
			PythonHandler(), JavaScriptHandler(), PhpHandler(), JavaHandler(),
			TypeScriptHandler(), HtmlHandler(), CssHandler(),
		]
		for handler in handlers:
			with self.subTest(language=handler.extension):
				for node_types in (
					handler.class_node_types,
					handler.function_node_types,
					handler.const_node_types,
					handler.comment_node_types,
				):
					self.assertIs(type(node_types), set)

	def test_sample_selected_nodes(self):
		project_root = Path(__file__).resolve().parents[1]
		samples: list[tuple[str, LanguageHandler]] = [
			('sample.py', PythonHandler()),
			('sample.java', JavaHandler()),
			('sample.php', PhpHandler()),
		]

		for sample_name, handler in samples:
			with self.subTest(sample=sample_name):
				source = (project_root / 'examples' / 'basic' / sample_name).read_bytes()
				root = handler.get_parser().parse(source).root_node
				self.assertFalse(root.has_error, sample_name)

				nodes = list(self._walk_nodes(root))
				comments = [
					node for node in nodes
					if node.type in handler.comment_node_types
				]
				recorder = RecordingNodeSearcher()
				SourceNodeSearch(handler, (recorder,)).search(
					root, SourceLineReader(source), root.has_error
				)
				selected_nodes = recorder.nodes
				self._assert_selection(root, selected_nodes, handler.comment_node_types)
				self.assertEqual(
					[node.id for node, kind in selected_nodes
					 if kind is SourceNodeKind.COMMENT and node.type in handler.comment_node_types],
					[node.id for node in comments],
				)
				self.assertTrue(
					any(kind is SourceNodeKind.NON_COMMENT for _, kind in selected_nodes)
				)
				if sample_name == 'sample.py':
					self.assertEqual(
						sum(kind is SourceNodeKind.COMMENT and node.type == 'string_content'
						    for node, kind in selected_nodes),
						10,
					)

				print(
					f'[{sample_name}] root={root.type}, nodes={len(nodes)}, '
					f'comments={len(comments)}, '
					f'comment_types={sorted({node.type for node in comments})}, '
					f'selected_nodes={len(selected_nodes)}'
				)
				for node, node_kind in selected_nodes:
					print(f'  selected={node.type} kind={node_kind.value} bytes={node.start_byte}:{node.end_byte}')
				for comment in comments:
					parent_type = (
						comment.parent.type if comment.parent is not None else None
					)
					start_line = source.count(b'\n', 0, comment.start_byte) + 1
					text = source[comment.start_byte:comment.end_byte].decode(
						'utf-8', errors='replace'
					).replace('\n', '\\n')
					print(
						f'  {comment.type} parent={parent_type} '
						f'line={start_line} bytes={comment.start_byte}:{comment.end_byte} '
						f'text={text[:80]!r}'
					)
				print(f'  node_types={Counter(node.type for node in nodes).most_common(8)}')

	def test_non_comment_boundaries(self):
		cases: list[tuple[LanguageHandler, bytes, list[bytes]]] = [
			(PythonHandler(), b'', []),
			(PythonHandler(), b' \n\t', []),
			(PythonHandler(), b'value = "# note"\n', [b'value = "# note"']),
			(PythonHandler(), b'"""# TODO: documentation"""\n', []),
			(PythonHandler(), 'value = "example" # note\r\n'.encode(),
			 ['value = "example"'.encode()]),
			(JavaHandler(), b'/*one*//*two*/', []),
			(JavaHandler(), b'/*one*/ \n /*two*/', []),
			(JavaHandler(), b'class T { int value = 1+2; }\n',
			 [b'class T { int value = 1+2; }']),
			(PythonHandler(), b'def f():\n    return 1\n', [b'def f():\n    return 1']),
		]
		for handler, source, expected_texts in cases:
			with self.subTest(language=handler.extension, source=source):
				root = handler.get_parser().parse(source).root_node
				self.assertFalse(root.has_error)
				recorder = RecordingNodeSearcher()
				SourceNodeSearch(handler, (recorder,)).search(
					root, SourceLineReader(source), root.has_error
				)
				self._assert_selection(root, recorder.nodes, handler.comment_node_types)
				self.assertEqual([
					source[node.start_byte:node.end_byte]
					for node, node_kind in recorder.nodes
					if node_kind is not SourceNodeKind.COMMENT
				], expected_texts)

	def test_deep_tree_without_recursive_selection(self):
		handler = JavaHandler()
		source = b'class T { void run() {' + b'{' * 1100 + b'/* deep */;' + b'}' * 1100 + b'}}'
		root = handler.get_parser().parse(source).root_node
		self.assertFalse(root.has_error)
		recorder = RecordingNodeSearcher()
		SourceNodeSearch(handler, (recorder,)).search(
			root, SourceLineReader(source), root.has_error
		)
		self._assert_selection(root, recorder.nodes, handler.comment_node_types)
		self.assertEqual(
			sum(kind is SourceNodeKind.COMMENT for _, kind in recorder.nodes), 1
		)

	def test_rejects_classification_on_parse_errors(self):
		handler = PythonHandler()
		source = b'def broken(\n# note\n'
		root = handler.get_parser().parse(source).root_node
		self.assertTrue(root.has_error)
		reader = SourceLineReader(source)
		for target in (FindTarget.COMMENT, FindTarget.NON_COMMENT):
			with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'parse errors'):
				extractor = FindRuleExtractor((
					FindRule('note', 'Note', re.compile('note'), target),
				))
				SourceNodeSearch(handler, (extractor,)).search(root, reader, True)
		extractor = FindRuleExtractor((FindRule('note', 'Note', re.compile('note')),))
		SourceNodeSearch(handler, (extractor,)).search(root, reader, True)
		results = extractor.get_results()
		self.assertEqual(results[0].matches[0].line_number, 2)

	def test_reader_caches_node_lines(self):
		source = b'/* first\r\nsecond */'
		handler = JavaHandler()
		root = handler.get_parser().parse(source).root_node
		recorder = RecordingNodeSearcher()
		reader = SourceLineReader(source)
		SourceNodeSearch(handler, (recorder,)).search(root, reader, root.has_error)
		node = recorder.nodes[0][0]
		lines = reader.read(node)
		self.assertIs(reader.read(node), lines)
		self.assertEqual([(line.line_number, line.text) for line in lines], [(1, '/* first'), (2, 'second */')])

	def test_evaluates_all_rules_before_next_node(self):
		source = b'first = 1; second = 2'
		handler = PythonHandler()
		root = handler.get_parser().parse(source).root_node
		reader = SourceLineReader(source)
		recorder = RecordingNodeSearcher()
		observer = Mock()
		first = Mock(wraps=re.compile('first'))
		second = Mock(wraps=re.compile('second'))
		observer.attach_mock(first, 'first')
		observer.attach_mock(second, 'second')
		extractor = FindRuleExtractor((FindRule('first', 'First', first), FindRule('second', 'Second', second)))
		SourceNodeSearch(handler, (recorder, extractor)).search(root, reader, root.has_error)
		expected = []
		for node, _ in recorder.nodes:
			text = '\n'.join(line.text for line in reader.read(node))
			expected.extend([call.first.finditer(text), call.second.finditer(text)])
		self.assertEqual(observer.mock_calls, expected)

	def test_disabled_rules_do_not_receive_nodes(self):
		handler = PythonHandler()
		root = handler.get_parser().parse(b'value = 1\n').root_node
		extractor = FindRuleExtractor()
		with patch.object(extractor, 'search_node', wraps=extractor.search_node) as search_node:
			SourceNodeSearch(handler, (extractor,)).search(
				root, SourceLineReader(b'value = 1\n'), root.has_error
			)
		search_node.assert_not_called()

	def _assert_selection(
		self,
		root: Node,
		selected_nodes: list[tuple[Node, SourceNodeKind]],
		comment_types: set[str],
	) -> None:
		previous_end = 0
		for node, node_kind in selected_nodes:
			self.assertNotEqual(node.id, root.id)
			self.assertGreater(node.end_byte, node.start_byte)
			self.assertGreaterEqual(node.start_byte, previous_end)
			previous_end = node.end_byte
			if node_kind is SourceNodeKind.COMMENT:
				self.assertIn(node.type, comment_types | {'string_content'})
				self.assertEqual(node.child_count, 0)
			else:
				self.assertFalse(any(child.type in comment_types for child in self._walk_nodes(node)))

	@staticmethod
	def _walk_nodes(root: Node) -> Iterator[Node]:
		pending = [root]
		while pending:
			node = pending.pop()
			yield node
			pending.extend(reversed(node.children))

