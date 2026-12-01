# Python Integration

[Documentation](../README.md) / Python Integration

Use tskel directly from a Python program to inspect tree-sitter objects, analyze
an existing tree, or generate text and diagrams. Start with the
[program customization overview](customization_overview.md) for installation and settings, or see
[extensions](customize_extensions.md) for injectable policies.

## Features and public entry points

| Task | Interface |
| --- | --- |
| Select a language handler | `from tskel import create_handler` |
| Parse bytes and retain their native tree | `from tskel import parse_source, ParsedSource` |
| Analyze caller-owned trees | `from tskel import SourceAnalyzer` |
| Read and parse one file | `from tskel import FileProcessor` |
| Extract rendered declarations | `from tskel import AstWalker` |
| Extract class and member values | `from tskel import StructureExtractor, FileStructure` |
| Inspect declaration types | `from tskel.models import ClassDeclaration, MemberDeclaration, ParameterDeclaration` |
| Reuse AST classification and source-line access | `from tskel.language_parser.source_nodes import SourceNodeSearch, SourceLineReader` |
| Extract relation evidence | `from tskel.relation.relation_extractor import RelationExtractor` |
| Construct a configured generator | `from tskel import GeneratorConfig, create_generator` |
| Reuse CLI options without CLI output | `from tskel import generate_from_args, parse_configuration` |
| Receive generated output and metadata | `from tskel import GenerationResult, PartitionDocument, ExtractionResult` |
| Format shared per-file outline lines | `from tskel import OutlineFormatter` |
| Replace complete output rendering | `from tskel import OutputRenderer, ContextGenerator` |

These examples use normal imports after installing tskel. They do not modify
`sys.path` or invoke a CLI subprocess.

Root imports are the simplest access path. For module-specific imports,
construction functions live in `tskel.integration.api`, extension contracts in
`tskel.integration.extensions`, extraction stages in `tskel.extraction`,
source discovery in `tskel.process.file_collector`, file input in
`tskel.process.file_processor`, and orchestration in
`tskel.process.context_generator`. Handler factories and concrete handlers live in
`tskel.language_handlers`. Shared language syntax, declaration styles, and source-node
utilities live in `tskel.language_parser`. Shared models remain in
`tskel.models`. Native parsing lives in
`tskel.language_parser.parsed_source`; caller-owned-tree analysis lives in
`tskel.extraction.source_analyzer`.

Complete output implementations live in `tskel.renderers`: import
`TextOutputRenderer` from `.text_output_renderer`, `JsonOutputRenderer` from
`.json_output_renderer`, or `DiagramOutputRenderer` from `.diagram_output_renderer`.
They share the `OutputRenderer`
contract. `OutlineFormatter.format_body()` handles the text body;
it does not create file headings, JSON envelopes, or partition indexes.
For constructor keywords, class responsibilities, and a runnable customization
example, see [replace output rendering](customize_extensions.md#replace-output-rendering).

`GeneratorConfig.globs` and direct `ContextGenerator(globs=...)` apply wildcard
selection before regex filters. Both glob and regex groups must match when set.
`SourcePathFilter` in `tskel.process.file_collector` owns this policy; `*` also matches
`/`. Supplied path filters or collectors own their selection behavior, so other
constructor selection options are not applied around them.

## Parse bytes and inspect native nodes

```python
from tskel import create_handler, parse_source

source = 'class Café:\n    def run(self, value: int = 1) -> str:\n        return str(value)\n'.encode('utf-8')
handler = create_handler('py')
parsed = parse_source(source, handler)
root = parsed.tree.root_node
if root.has_error:
    raise ValueError('Source contains syntax errors.')

print(root)
declaration = root.named_children[0]
print(declaration.start_point.row + 1)
print(parsed.source[declaration.start_byte:declaration.end_byte].decode('utf-8'))
```

`parsed.tree` is a native tree-sitter `Tree`; its root and children are native
`Node` objects. Printing the root uses tree-sitter's S-expression representation.
Byte offsets apply to the original bytes, so slice before decoding UTF-8.
Tree-sitter rows are zero-based; add one for a displayed line number.

`create_handler()` accepts registered extensions such as `py`, `.py`, `PY`, and
`py3`, rather than filenames or style names. Unknown extensions raise `ValueError`.
It creates a fresh instance of the selected handler.

## Analyze a tree you already have

```python
from tskel import ParsedSource, SourceAnalyzer, create_handler

source = b'class Repo:\n    def save(self, value: int = 1) -> str:\n        return str(value)\n'
handler = create_handler('py')
tree = handler.get_parser().parse(source)
parsed = ParsedSource(source=source, tree=tree, handler=handler)

result = SourceAnalyzer(handler, extract_structure=True).analyze(
    parsed, source_name='editor_buffer.py',
)
for declaration in result.structure.classes:
    print(declaration.qualified_name)
    for member in declaration.members:
        print(member.name, member.type_name)
```

Analysis performs no file read or parser call. Supply the original bytes and the
same handler instance used by the analyzer. The context does not verify that an
arbitrary tree matches its bytes; mismatched handler instances raise `ValueError`.

`ParsedSource` is frozen, but its native tree remains mutable. The supported
analysis examples treat it as read-only. Concurrent edits and parser sharing
between threads have no supported safety contract.

`ExtractionResult` contains detached values rather than native nodes. Set
`extract_structure=True` to populate `result.structure`; this path returns
structured declarations instead of rendered `structure_lines`. Relation analysis
is disabled unless explicitly enabled through relation settings. Search state is
reset for each analyzed source.

For a file-backed operation, use:

```python
from tskel import FileProcessor, create_handler

result = FileProcessor(create_handler('py'), extract_structure=True).process('examples/basic/sample.py')
print(result.class_names)
```

`FileProcessor.process()` reads and parses the file. Use `SourceAnalyzer` when
your program already owns the tree.

## Use individual extractors

Continue with `parsed` from the existing-tree example:

```python
from tskel import AstWalker, StructureExtractor
from tskel.relation.relation_extractor import RelationExtractor

root = parsed.tree.root_node
walk = AstWalker(parsed.handler).walk_with_metadata(root, parsed.source)
structure = StructureExtractor(parsed.handler, comment_types=set()).extract(root, parsed.source)
facts = RelationExtractor(parsed.handler).extract(root, parsed.source)
print(walk.class_names, structure.class_names, len(facts))
```

All three consume the same tree and bytes. `StructureExtractor` returns
`ClassDeclaration` and `MemberDeclaration` values, including bases and typed
parameters. Its containers can also represent interfaces or structs; check
`declaration.kind` when selecting only classes. Relation facts are source
evidence, not a resolved project graph.

For one function node, use `parsed.handler.is_function_node(node)` to select it,
then `parsed.handler.parse_function(node, parsed.source)`. A successful result is
a `MemberDeclaration`; inspect `parameter_declarations` for each parameter's
`name`, `type_name`, and `default_value`.

## Generate output and inspect metadata

```python
from tskel import GeneratorConfig, create_generator

config = GeneratorConfig(public_only=True, enable_comment=False, format='mermaid', globs=['*.py'])
generator = create_generator(config)
generation = generator.generate_with_report(['examples/basic/sample.py'])
print(generation.document)
print(generation.report)
print(generation.processed_file_count, generation.total_size_bytes)
```

Use `generate(paths)` when you need only a string. `generate_with_report()`
returns `GenerationResult` with `document`, `report`, `processed_file_count`,
`class_names`, `total_size_bytes`, and `partitions`. A `PartitionDocument` has
`relative_path`, `document`, and `class_names`.

The standard `report` uses one line, such as `Source files: 1 files / 0.26 KB`.
The size is the sum of selected input-source bytes displayed in KB. `total_size_bytes`
retains that source-byte total as an integer, independent of the output format.

The factory performs no generation, YAML discovery, printing, or saving during
construction. Its defaults follow `GeneratorConfig`, including enabled
documentation comments. Direct `ContextGenerator` construction disables those
comments by default. Settings such as `paths`, `segment`, `file`, and
`segment_dir` do not cause factory-side execution; pass generation paths and
segmentation explicitly.

For caller-controlled segmentation and saving:

```python
from pathlib import Path
from tskel import Segment, create_generator

generation = create_generator().generate_with_report(
    ['examples/basic/sample.py'], segment=Segment.DEPTH_1, partition_prefix='parts',
)
destination = Path('output/context')
destination.mkdir(parents=True, exist_ok=True)
(destination / 'index.txt').write_text(generation.document, encoding='utf-8')
for partition in generation.partitions:
    path = destination / 'parts' / partition.relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(partition.document, encoding='utf-8')
```

This code explicitly writes files and overwrites matching destinations. Use
`Segment.NONE` for one document, `Segment.DEPTH_1` through `Segment.DEPTH_5`
for directory grouping, or `Segment.FILE` for one partition per source file.
Direct generation still accepts legacy values `0` through `5` and `'file'`.

## Reuse CLI options or load YAML explicitly

```python
from tskel import generate_from_args, parse_configuration

args = ['examples/basic/sample.py', '--config', 'examples/basic/tskel.yaml', '--public-only']
config = parse_configuration(args)
generation = generate_from_args(args)
print(generation.class_names)
```

Both calls use the shared CLI schema and YAML discovery. Passing arguments to
both calls reads configuration twice; use only the call your program needs.
Argument lists exclude the executable name. Shell strings are not accepted.
Relative paths use the process working directory.

`generate_from_args()` returns data without printing, saving, or exiting.
`--file` still controls effective segmentation and partition-link preparation:
an explicit `--segment` enables the default file destination if needed, including
when YAML selects display. This prepares partitions without writing them. YAML
segmentation alone does not enable file output. For CLI display and saving, call
`tskel.cli.main(argv)` instead.

To load a chosen YAML configuration before explicit factory construction:

```python
from tskel import create_generator
from tskel.configuration import CliOverrides, ConfigurationLoader

config = ConfigurationLoader().load(CliOverrides(
    config='examples/basic/tskel.yaml', paths=['examples/basic/sample.py'],
))
document = create_generator(config).generate(config.paths)
```

Library argument errors raise `argparse.ArgumentError`. Invalid configuration
raises `ConfigurationError` from `tskel.configuration`. Help raises
`CliHelpRequested` from `tskel`, carrying `help_text`, without printing or exiting.
File access errors remain exceptions. Native parse errors are reported through
the tree; a returned tree alone does not prove the source is valid.

## Runnable command examples

| Directory | Programs |
| --- | --- |
| [parsing/](../../examples/extends/parsing/README.md) | [inspect_tree.py](../../examples/extends/parsing/inspect_tree.py), [inspect_function.py](../../examples/extends/parsing/inspect_function.py), [inspect_syntax_errors.py](../../examples/extends/parsing/inspect_syntax_errors.py) |
| [analysis/](../../examples/extends/analysis/README.md) | [reuse_parsed_tree.py](../../examples/extends/analysis/reuse_parsed_tree.py), [extract_structure.py](../../examples/extends/analysis/extract_structure.py) |
| [output/](../../examples/extends/output/README.md) | [generate_text.py](../../examples/extends/output/generate_text.py), [generate_with_config.py](../../examples/extends/output/generate_with_config.py), [generate_from_yaml.py](../../examples/extends/output/generate_from_yaml.py), [custom_report.py](../../examples/extends/output/custom_report.py), [save_partitions.py](../../examples/extends/output/save_partitions.py) |

```sh
python examples/extends/parsing/inspect_tree.py
python examples/extends/analysis/reuse_parsed_tree.py
python examples/extends/output/generate_with_config.py
python examples/extends/output/save_partitions.py ./output/partitions
```

The saving example creates files only under the explicit destination. Examples
with built-in inputs locate them relative to their own files. Importing example
modules performs no parsing, printing, or saving.

For a short result you can inspect directly, run:

```sh
python examples/extends/analysis/extract_structure.py
```

This prints each class followed by a list of members extracted from the
[Python fixture](../../examples/basic/sample.py):

**Result:**

```text
Base ['calculate', '__init__']
Calculator ['MAX_RETRIES', '__init__', 'repository', 'add', 'add2', 'multiply', '_reset']
```

## Consume structured JSON

```python
import json
from tskel import generate_from_args

result = generate_from_args(["examples/basic/sample.py", "--format", "json"])
document = json.loads(result.document)
for file in document["files"]:
    for declaration in file["declarations"]:
        print(declaration["kind"], declaration["qualified_name"])
```

Use `GeneratorConfig(format="json", json_level=3)` to request declaration
details through the Python API. The default level is 5.

Schema version 2 replaces the formatted outline with declarations and source
metadata. See the [JSON contract](../reports/json_format.md).
