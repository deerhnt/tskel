# Reuse trees and extract structures

Install tskel with `python -m pip install -e .` from the project directory.
These programs inspect class and member metadata without executing source code.

| Program | Command from the project directory | Expected result |
| --- | --- | --- |
| [reuse_parsed_tree.py](reuse_parsed_tree.py) | `python examples/extends/analysis/reuse_parsed_tree.py` | `Calculator` metadata from shared analysis and individual extractors after one parse. |
| [extract_structure.py](extract_structure.py) | `python examples/extends/analysis/extract_structure.py` | Detached class names and members from file-based processing. |

`ParsedSource` keeps the native tree, original bytes, and matching handler
instance together. `SourceAnalyzer.analyze()` consumes this context without
parsing again. Direct `AstWalker`, `StructureExtractor`, and `RelationExtractor`
calls remain available. Their detached output values do not contain native nodes.
The file-facing `FileProcessor` reads and parses internally instead.

Default inputs are resolved relative to `__file__`. Importing either program has
no parsing, printing, or saving side effects. See [Python Integration](../../../docs/python/customize_python.md)
and [native parsing examples](../parsing/README.md).
