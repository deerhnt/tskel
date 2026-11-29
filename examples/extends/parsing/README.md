# Inspect native tree-sitter objects

Install tskel with `python -m pip install -e .` from the project directory.
These programs parse source bytes without executing the analyzed code.

| Program | Command from the project directory | Expected result |
| --- | --- | --- |
| [inspect_tree.py](inspect_tree.py) | `python examples/extends/parsing/inspect_tree.py` | Function names, line numbers, byte offsets, and original source text. |
| [inspect_function.py](inspect_function.py) | `python examples/extends/parsing/inspect_function.py` | `greet str`, parameter `value int 1`, and escaped UTF-8 source text. |
| [inspect_syntax_errors.py](inspect_syntax_errors.py) | `python examples/extends/parsing/inspect_syntax_errors.py` | `has_error: True` and recovery-node locations for intentionally invalid bytes. |

Native `Tree` and `Node` objects remain accessible. Apply byte offsets to the
original bytes and decode the selected slice afterward. Error recovery is not a
proof of valid source syntax. Default file inputs are resolved from `__file__`,
so the launch directory does not change them. Importing a program has no parsing,
printing, or saving side effects.

Continue with [analysis examples](../analysis/README.md) to reuse parsed trees.
