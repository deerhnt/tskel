# Extension Customization

[Documentation](../README.md) / Extension Customization

Reuse tskel's CLI options while injecting application-specific behavior. Two
small abstract contracts handle extracted values and rendered output. No plugin
registry, dynamic class loading, or YAML extension declarations are needed.

The contracts are defined in `tskel.integration.extensions` and exported from
`tskel`. Shared generator construction is defined in `tskel.integration.api`.

See [customization](customization_overview.md) for the available settings and
[Python integration](customize_python.md) for direct
module use. All commands below run from an installed repository checkout.

## Features and extension points

| Extension point | Input | Purpose |
| --- | --- | --- |
| `ExtractionTransform.transform(parsed, result)` | Original `ParsedSource` and standard `ExtractionResult` | Inspect native ASTs, collect values for the caller, or modify extracted policy. |
| `OutputTransform.transform(output, output_format)` | Rendered output and its format name | Modify text, JSON, PlantUML, or Mermaid output before display or saving. |
| `create_generator(report_builder=...)` | An instance of `tskel.output.report.ReportBuilder` | Customize aggregate reports while retaining standard counts and class metadata. |
| Existing constructor injections | Specific extraction or rendering collaborators | Replace stages when a post-processing transform is insufficient. |

Pass one extension instance per keyword. Omission uses standard behavior; no
no-op object is required. An instance is reused during sequential processing.

Custom commands can forward repeatable `--glob` together with `--filter`
through the same shared parser. YAML `globs` and CLI patterns are merged normally.
Selection uses glob first, regex second, then the current Gitignore rules.
Direct `ContextGenerator(globs=...)` also supports this selection. A supplied
collector or `SourcePathFilter` owns selection instead of the default settings;
see [configuration](../configuration/configuration.md#glob-and-regex-selection).

## Print the original native AST

```python
from tskel import ExtractionResult, ExtractionTransform, ParsedSource, generate_from_args

class AstPrinter(ExtractionTransform):
    """Display native root nodes without changing standard extraction values."""

    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        print(parsed.tree.root_node)
        return result

generation = generate_from_args(
    ['examples/basic/sample.py', '--config', 'examples/basic/tskel.yaml'],
    extraction_transform=AstPrinter(),
)
```

The extension receives the existing native tree and original UTF-8 bytes. It
does not read or parse again. `print(root_node)` emits tree-sitter's native
S-expression, describing node types and fields rather than identifier text.
Printing here is an explicit extension side effect; ordinary library generation
does not print on its own.

`SourceAnalyzer` invokes the transform once per successfully processed file,
after enabled extraction stages and before project relation resolution,
reporting, partitioning, or rendering. The same boundary is available through
`SourceAnalyzer(..., extraction_transform=...)` and
`FileProcessor(..., extraction_transform=...)`.

The transform cannot replace a failed standard extraction or skip its stages.
Keep the tree and source consistent, and do not edit the native tree during
analysis. Thread safety and concurrent tree editing are not promised.

## Collect values for the calling program

The repository provides two collectors:

| Collector | Values available after generation | Scope |
| --- | --- | --- |
| `FunctionCollector.functions` | Existing `MemberDeclaration` values with return types and typed/defaulted parameters | Native function nodes, including nested and private functions. Names are not file-qualified. |
| `ClassCollector.classes` | Existing `ClassDeclaration` values with qualified names, bases, members, and source ranges | Containers of kind `class`, following `StructureExtractor` traversal. Interfaces and structs are excluded. |

For example, from the repository root:

```python
from tskel import generate_from_args
from examples.extends.extensions.collect_classes import ClassCollector

collector = ClassCollector()
generation = generate_from_args(
    ['examples/basic/sample.py', '--config', 'examples/basic/tskel.yaml'],
    extraction_transform=collector,
)
for declaration in collector.classes:
    print(declaration.qualified_name, declaration.bases)
    for member in declaration.members:
        print(member.name, member.type_name)
```

`examples/extends` contains repository examples, not installed tskel entry points.
Use their source as the basis for your own extension. Both collectors return the
original extraction result and retain detached values rather than native nodes.
Values accumulate across files; use a fresh instance for each independent run.
Their collection policy is independent of rendered output visibility settings.
The class collector disables documentation comments and includes private members.

## Change extracted values

An extraction transform can return an adjusted result with `dataclasses.replace`:

```python
from dataclasses import replace
from tskel import ExtractionResult, ExtractionTransform, ParsedSource

class ClearTags(ExtractionTransform):
    """Remove tag findings while preserving other extraction values."""

    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        return replace(result, comment_tags=[])
```

Standard settings run first. Filters are not reapplied after a transform changes
values. Preserve file identity and byte-size metadata. If you change declarations,
keep class names, rendered lines and spans, structured declarations, and relation
facts consistent. The library does not infer corresponding edits.

For a tag-specific policy that retains other tags, see
[custom_extraction.py](../../examples/extends/extensions/custom_extraction.py).

## Customize rendered output

```python
from tskel import OutputTransform, create_generator

class TextHeaderTransform(OutputTransform):
    """Add a heading only to text output."""

    def transform(self, output: str, output_format: str) -> str:
        if output_format == 'text':
            return '# Application context\n\n' + output
        return output

generator = create_generator(output_transform=TextHeaderTransform())
document = generator.generate(['examples/basic/sample.py'])
```

The output format is `text`, `plantuml`, `mermaid`, or `json`.
For JSON, decode with `json.loads`, change values, and serialize with `json.dumps`
if needed. Fields omitted at lower [JSON detail levels](../reports/json_format.md#detail-levels)
are also absent from the transform input. Custom output is not
reparsed or validated by tskel. The transform runs after
rendering, once for the main document and once per returned partition. It also
runs for empty output. `generate()` applies it once to its returned string;
`generate_with_report()` does not apply it twice to the main document.

Preserve format syntax and partition links. Reports, status messages, filenames,
destinations, and metadata are outside this transform. Returning an empty string
is valid and does not request fallback.

## Forward CLI options or consume results

A custom command can keep the normal CLI display, saving, help, and errors:

```python
from tskel.cli import main

if __name__ == '__main__':
    main(output_transform=TextHeaderTransform())
```

This excerpt uses `TextHeaderTransform` from the preceding example. Put that
definition in your command module or import it from your own extension module.
An omitted `argv` reads the custom command's process arguments. To replace them,
pass a `list[str]` without an executable name as the first argument.

For return-only generation, compose the same extension types:

```python
from tskel import generate_from_args

generation = generate_from_args(
    ['examples/basic/sample.py', '--config', 'examples/basic/tskel.yaml'],
    extraction_transform=ClearTags(),
    output_transform=TextHeaderTransform(),
)
```

This continues the definitions above. The call reads configuration and source
files but does not display or save its result. `--file` still affects CLI-style
segmentation and link preparation. Extensions may perform explicit side effects,
such as the AST printing example.

## Customize aggregate reports

```python
from collections.abc import Iterable
from tskel import ExtractionResult, create_generator
from tskel.output.report import ReportBuilder

class ApplicationReportBuilder(ReportBuilder):
    """Add a report heading while retaining the standard aggregate values."""

    def build(self, results: Iterable[ExtractionResult]) -> tuple[str, int, list[str], int]:
        report, count, class_names, size = super().build(results)
        return 'Application report\n' + report, count, class_names, size

generation = create_generator(report_builder=ApplicationReportBuilder()).generate_with_report(
    ['examples/basic/sample.py'],
)
print(generation.report)
```

`build()` returns report text, source-file count, class names, and total bytes.
The input can be a one-shot iterable; aggregate it once. The `report_builder`
keyword is available on `create_generator()` and `ContextGenerator`, rather
than `generate_from_args()` or `tskel.cli.main()`.

The [in-process example](../../examples/extends/extensions/generate_in_process.py)
combines an output heading with an extraction policy that removes TODO tags
from this input:

```sh
python examples/extends/extensions/generate_in_process.py examples/basic/sample.py --comment=0
```

The generated outline begins with the application heading and keeps the other
tags:

**Result:**

```text
# Application context

## sample.py [entry]

### Comment Tags

L8 - FIXME: This fix test.
L9 - REVIEW: This review test.
L10 - HACK: This hack test.
L11 - XXX: This xxx test.
L12 - NOTE: This note test.
```

## Errors and lifecycle

| Condition | Library behavior | CLI behavior |
| --- | --- | --- |
| Invalid argument syntax or value | Raises `argparse.ArgumentError` without output or process exit. | Shows usage/error and exits with code 2. |
| Invalid YAML or configuration | Raises `ConfigurationError`. | Shows the error and exits with code 1. |
| `--help` or `-h` | Raises `CliHelpRequested` with `help_text` before reading configuration or source. | Displays help and returns successfully. |
| Extension error | Propagates without silently substituting standard output. | Existing value/I/O error handling applies; unexpected failures remain errors. |

`ConfigurationError` is imported from `tskel.configuration`;
`CliHelpRequested` is exported from `tskel`. Catch help in a return-only program
when you want to display it yourself. Supply concrete extension instances, not
classes or callbacks. No global registration or extension-ordering system is used.

For complete stage replacement, existing constructors accept low-level
collaborators: `ContextGenerator` supports collectors, processor factories,
output renderers, outline formatters, diagram notation, relation resolvers, and graph builders; `SourceAnalyzer` supports
walkers, searchers, and structured/relation extractors. These interfaces have
stage-specific contracts. Use the two transforms for smaller policy changes.

## Replace output rendering

Use `ContextGenerator` directly when you need to replace rendering itself.
`create_generator()` and the CLI-option entry points expose transforms rather
than these lower-level rendering dependencies.

| Constructor keyword | Contract | Scope |
| --- | --- | --- |
| `outline_formatter` | `OutlineFormatter.format_body(...) -> list[str]` | Per-file body in the default text renderer. |
| `output_renderer` | `OutputRenderer.render(extracted, segment, partition_prefix)` | Complete output and partition assembly. |
| `diagram_notation` | `DiagramNotation.render(graph, links=(), overview=False)` | Graph syntax in the default diagram renderer. |

Complete renderers live in `tskel.renderers.text_output_renderer.TextOutputRenderer`,
`tskel.renderers.json_output_renderer.JsonOutputRenderer`, and
`tskel.renderers.diagram_output_renderer.DiagramOutputRenderer`. Their common base is
`OutputRenderer`, also exported from `tskel`. Text-specific headers, joining,
and partition indexes belong to the text renderer. JSON serialization belongs
to the JSON renderer, which applies the requested detail level before output transforms.

For example, add a text heading while keeping standard source rendering and
partition behavior:

```python
from tskel import ContextGenerator, OutlineFormatter, create_handler
from tskel.renderers.text_output_renderer import TextOutputRenderer
from tskel.relation.relation_models import RelationConfigure
from tskel.relation.relation_resolver import RelationResolver

class ApplicationTextRenderer(TextOutputRenderer):
    """Add an application heading to each text document."""

    def format_document(self, file_blocks: list[list[str]]) -> str:
        return '# Application\n' + super().format_document(file_blocks)

renderer = ApplicationTextRenderer(
    outline_formatter=OutlineFormatter(),
    resolver=RelationResolver(),
    settings=RelationConfigure(),
)
generator = ContextGenerator(
    [create_handler('py')], output_format='text', output_renderer=renderer,
)
generation = generator.generate_with_report(['examples/basic/sample.py'])
print(generation.document)
```

The renderer receives `segment` as a `tskel.Segment` enum member.
Its `validate_segment(segment)` runs before source discovery;
`requires_structure` tells the default file processor whether to extract detached
declarations. `render()` receives `(ExtractionResult, relative_path)` pairs and
returns `(output_text, partitions)`, where partitions are `PartitionDocument`
values. It performs no source reads, printing, saving, or report aggregation.
The generator applies output transforms afterwards and builds reports as usual.

A supplied `output_renderer` is used directly. Other rendering constructor
keywords configure only default renderer selection. Match the renderer to
`output_format`, which still identifies the format passed to output transforms.
If you also provide a processor factory, it must produce the extraction data
that your renderer requires.

Diagram notation lives in `tskel.output.diagram_notation`: `DiagramNotation`
defines the graph contract; `PlantUmlNotation` and `MermaidNotation` implement
the two syntaxes. Graph construction stays in `DiagramGraphBuilder`.

## Runnable command examples

| Program | Purpose |
| --- | --- |
| [forward_cli_options.py](../../examples/extends/extensions/forward_cli_options.py) | Forward the custom command's options unchanged. |
| [print_ast.py](../../examples/extends/extensions/print_ast.py) | Print each original native root node. |
| [collect_functions.py](../../examples/extends/extensions/collect_functions.py) | Collect function declarations for the calling program. |
| [collect_classes.py](../../examples/extends/extensions/collect_classes.py) | Collect classes, bases, and member metadata. |
| [custom_extraction.py](../../examples/extends/extensions/custom_extraction.py) | Remove TODO tags from files declaring functions while retaining other values. |
| [custom_output.py](../../examples/extends/extensions/custom_output.py) | Add a text heading before normal CLI display or saving. |
| [generate_in_process.py](../../examples/extends/extensions/generate_in_process.py) | Compose extraction/output policies and consume the returned result. |
| [custom_report.py](../../examples/extends/output/custom_report.py) | Customize the aggregate report through the generator factory. |

```sh
python examples/extends/extensions/print_ast.py examples/basic/sample.py
python examples/extends/extensions/collect_classes.py examples/basic/sample.py
python examples/extends/extensions/custom_output.py examples/basic/sample.py
python examples/extends/output/custom_report.py
```

See the [extension example guide](../../examples/extends/extensions/README.md) for
additional commands and expected behavior. Samples have main guards; importing
them performs no analysis or output. The Git checkout's `tests/extend_test/`
suite covers public imports and dependency injection.
