"""Inspect a recovered tree for intentionally invalid source bytes.

Examples:
    python examples/extends/parsing/inspect_syntax_errors.py
    python -m examples.extends.parsing.inspect_syntax_errors
"""

from tskel import create_handler, parse_source


def main() -> None:
    """Report error and missing nodes without assuming a fixed recovery layout."""
    parsed = parse_source(b"class Example(:\n    pass\n", create_handler("py"))
    print("has_error:", parsed.tree.root_node.has_error)
    pending = [parsed.tree.root_node]
    while pending:
        node = pending.pop()
        if node.type == "ERROR" or node.is_missing:
            print(node.type, "missing:", node.is_missing, "line:", node.start_point.row + 1)
        pending.extend(reversed(node.children))


if __name__ == "__main__":
    main()
