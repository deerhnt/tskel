from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pytest
from tree_sitter import Language, Node, Parser
import tree_sitter_java as tsjava
import tree_sitter_php as tsphp
import tree_sitter_python as tspython

# Run from the tskel project root:
#   python -m pytest tests/test_tree_sitter_raw_analysis.py -q
#   python -m pytest tests/test_tree_sitter_raw_analysis.py -q -s

SAMPLE_DIRECTORY = Path(__file__).resolve().parents[1] / 'examples' / 'basic'
GRAMMARS = (
    ('python', 'sample.py', Language(tspython.language()), {'comment'}),
    ('java', 'sample.java', Language(tsjava.language()), {'line_comment', 'block_comment'}),
    ('php', 'sample.php', Language(tsphp.language_php()), {'comment'}),
)


def _walk_nodes(root: Node) -> Iterator[Node]:
    cursor = root.walk()
    while True:
        yield cursor.node
        if cursor.goto_first_child():
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return


@pytest.mark.parametrize(
    ('language_name', 'sample_name', 'language', 'comment_node_types'),
    GRAMMARS,
    ids=[grammar[0] for grammar in GRAMMARS],
)
def test_sample_tree_sitter_nodes(
    language_name: str,
    sample_name: str,
    language: Language,
    comment_node_types: set[str],
) -> None:
    source = (SAMPLE_DIRECTORY / sample_name).read_bytes()
    tree = Parser(language).parse(source)
    root = tree.root_node
    nodes = list(_walk_nodes(root))
    comments = [node for node in nodes if node.type in comment_node_types]

    assert not root.has_error, sample_name
    assert len(nodes) > 1
    assert comments

    print(
        f'[{language_name}] root={root.type}, nodes={len(nodes)}, '
        f'comments={len(comments)}, '
        f'comment_types={sorted({node.type for node in comments})}'
    )
    for node in nodes:
        parent_type = node.parent.type if node.parent is not None else None
        text = source[node.start_byte:node.end_byte].decode(
            'utf-8', errors='replace'
        ).replace('\n', '\\n')
        print(
            f'  {node.type} named={node.is_named} parent={parent_type} '
            f'bytes={node.start_byte}:{node.end_byte} '
            f'points={node.start_point}:{node.end_point} '
            f'children={node.child_count}/{node.named_child_count} text={text[:80]!r}'
        )
    print(f'  node_types={Counter(node.type for node in nodes).most_common(12)}')


def test_tree_sitter_comment_types_are_grammar_nodes() -> None:
    python_root = Parser(Language(tspython.language())).parse(
        b'value = "# not a comment"\n# actual\n'
    ).root_node
    java_root = Parser(Language(tsjava.language())).parse(
        b'class Sample { String value = "// not a comment"; // actual\n}'
    ).root_node
    php_root = Parser(Language(tsphp.language_php())).parse(
        b'<?php $value = "// not a comment"; // actual\n'
    ).root_node

    python_comments = [node for node in _walk_nodes(python_root) if node.type == 'comment']
    java_comments = [
        node for node in _walk_nodes(java_root)
        if node.type in {'line_comment', 'block_comment'}
    ]
    php_comments = [node for node in _walk_nodes(php_root) if node.type == 'comment']

    assert len(python_comments) == 1
    assert len(java_comments) == 1
    assert len(php_comments) == 1