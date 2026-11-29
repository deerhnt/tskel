"""Inspect native nodes and original source ranges.

Examples:
    python examples/extends/parsing/inspect_tree.py
    python -m examples.extends.parsing.inspect_tree
"""

from pathlib import Path

from tskel import create_handler, parse_source


def main() -> None:
    """Parse the sample without executing it and print function source ranges."""
    path = Path(__file__).resolve().parents[3] / "examples/basic/sample.py"
    parsed = parse_source(path.read_bytes(), create_handler(".PY"))
    root = parsed.tree.root_node
    if root.has_error:
        raise ValueError("The sample source contains syntax errors.")
    pending = [root]
    while pending:
        node = pending.pop()
        if parsed.handler.is_function_node(node):
            name = parsed.handler.extract_name(node, parsed.source)
            text = parsed.source[node.start_byte:node.end_byte].decode("utf-8")
            print(f"{name}: line {node.start_point.row + 1}, bytes {node.start_byte}:{node.end_byte}")
            print(text)
        pending.extend(reversed(node.named_children))


if __name__ == "__main__":
    main()
