---
name: tskel-extend
description: >-
  Integrate tskel into Python programs, inspect native tree-sitter trees, and
  customize extraction, rendering, or reports through existing interfaces.
---

# Extend tskel

## Overview

Use Python interfaces of `tskel` to analyze native Tree-sitter trees, generate
output in process, and customize extraction, rendering, or aggregate reports.

## When to Use

Use this skill when embedding `tskel` in Python, reusing an existing syntax tree,
forwarding CLI arguments from a custom program, or implementing an extension hook.

## Workflow

1. Choose an existing interface and read its relevant bundled reference.
2. Implement the requested integration or customization.
3. Verify the changed result and unaffected behavior with a small example.

Use the installed `tskel` package and existing integration points. Prefer standard settings when
they already provide the requested behavior; do not add a plugin registry, YAML extension
schema, or a second generation pipeline.

## Choose the Interface

| Task | Interface |
| --- | --- |
| Parse UTF-8 bytes and inspect native nodes | `create_handler()` and `parse_source()` |
| Analyze an existing native tree | `ParsedSource` and `SourceAnalyzer` |
| Read and analyze one source file | `FileProcessor` |
| Generate with explicit settings | `GeneratorConfig` and `create_generator()` |
| Reuse CLI arguments and receive results | `generate_from_args(list[str])` |
| Inspect or adjust per-file extraction | `ExtractionTransform` |
| Adjust rendered documents | `OutputTransform` |
| Change the aggregate text in `GenerationResult.report` | `create_generator(report_builder=...)` |
| Replace an entire processing or rendering stage | Existing constructor injections |

**Essential guidance is included here and in the bundled references.** Read [Python
integration](references/python-integration.md) for existing-tree analysis, generation, CLI
forwarding, result handling, and saving. Read [Extension
contracts](references/extension-contracts.md) for transforms, reports, and complete renderer
replacement. Neither workflow requires opening `docs`.

Commands and source paths below assume the `tskel` project directory. Repository example
programs are not installed commands. If needed, install the checkout with
`python -m pip install -e .`; inspect the existing environment before changing it. Analyzed
source is parsed, not executed.

## Inspect a Native Tree

```python
from tskel import create_handler, parse_source

source = b'class Repo:\n    def save(self):\n        pass\n'
handler = create_handler('py')
parsed = parse_source(source, handler)
if parsed.tree.root_node.has_error:
    raise ValueError('Source contains syntax errors.')
node = parsed.tree.root_node.named_children[0]
print(node.type)
print(parsed.source[node.start_byte:node.end_byte].decode('utf-8'))
```

This prints `class_definition` and the class source. `parsed.tree` and its nodes are native
tree-sitter objects. Slice original bytes before decoding; node rows are
zero-based. `create_handler()` takes an extension selector such as `py`, not a filename. Keep
the source, tree, and handler consistent.

## Customize Output

```python
from tskel import OutputTransform, create_generator

class TextHeader(OutputTransform):
    """Add an application heading while retaining non-text formats."""

    def transform(self, output: str, output_format: str) -> str:
        return '# Application context\n\n' + output if output_format == 'text' else output

generator = create_generator(output_transform=TextHeader())
document = generator.generate(['examples/basic/sample.py'])
print(document)
```

The text starts with `# Application context`. Construction and generation do not print or save;
the example's final `print` explicitly displays the returned text. Output transforms change
documents, not reports, filenames, or metadata. They run for the main document and each
partition. Preserve syntax and partition links; decode and serialize JSON rather than adding a
plain-text prefix.

## Implement and Verify

- Inspect the selected public interfaces and nearby runnable examples before
  editing a custom program. Import from `tskel` when the symbol is exported there.
- Supply extension instances, not classes or callbacks. Instances may retain state
  across files; use a fresh collector for each independent run.
- Keep extraction source and trees unchanged. Preserve file identity, byte counts,
  and consistency between declarations, class names, rendered lines, and relations.
- Verify the requested customization with a small example, including relevant
  non-text formats and partitions for output changes. Do not claim that merely
  returning a tree proves valid syntax or that a transform validates its own output.

## Further Customization Details

For detailed customization guidance and additional examples, consult the documents in `docs/`
when the project checkout is available:

- [Program Customization Overview](../../docs/python/customization_overview.md):
  feature choices and execution boundaries.
- [Python Integration](../../docs/python/customize_python.md): native trees, extraction,
  generation, configuration, and saving.
- [Extension Customization](../../docs/python/customize_extensions.md): transforms,
  CLI forwarding, reports, renderer replacement, and lifecycle.

The essential instructions remain available in this skill and its bundled references.
