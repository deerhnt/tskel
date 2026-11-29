# Extension Contracts

Import `ExtractionTransform`, `OutputTransform`, `ExtractionResult`, and
`ParsedSource` from `tskel`. Supply concrete instances through `extraction_transform`
and `output_transform` on `create_generator()`, `generate_from_args()`, or
`tskel.cli.main()`. Omitted transforms retain standard behavior; no registration,
YAML class names, or no-op object is needed.

## Extraction Transforms

```python
from dataclasses import replace
from tskel import ExtractionResult, ExtractionTransform, ParsedSource, generate_from_args

class ClearTags(ExtractionTransform):
    """Remove tag findings while retaining other extraction values."""

    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        return replace(result, comment_tags=[])

generation = generate_from_args(
    ['examples/basic/sample.py'], extraction_transform=ClearTags(),
)
```

The transform receives original bytes and the existing native tree once per
successfully processed file. It runs after standard extraction and before project
relation resolution, reports, partitions, and rendering. It cannot bypass failed
extraction or skip earlier stages. Settings run first; filters are not reapplied
after a transform changes values.

Preserve file identity and byte counts. Changes to declarations may require matching
changes to class names, rendered lines and spans, detached structures, and relation
facts; tskel does not infer them. Do not mutate the tree. The same hook is available
on `SourceAnalyzer` and `FileProcessor`.

For collection without changing standard output, retain detached values on your
instance and return the original result. Repository examples
`examples/extends/extensions/collect_classes.py` and `collect_functions.py` illustrate
this. Values accumulate across files; create a fresh instance for a new run. Their
collection policy is separate from rendered visibility settings. Do not assume
they contain only public members or retain native nodes.

To inspect native nodes through the hook, collect detached text rather than
retaining trees after the run. This minimal Python example collects top-level
class definitions and leaves ordinary extraction unchanged:

```python
from tskel import ExtractionResult, ExtractionTransform, ParsedSource, generate_from_args

class ClassSources(ExtractionTransform):
    """Collect top-level Python class source from the existing parse tree."""

    def __init__(self) -> None:
        self.sources: list[str] = []

    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        """Append class text while retaining the original extraction result."""
        for node in parsed.tree.root_node.named_children:
            if node.type == 'class_definition':
                self.sources.append(parsed.source[node.start_byte:node.end_byte].decode('utf-8'))
        return result

collector = ClassSources()
generation = generate_from_args(
    ['examples/styles/repo.py', '--lang=py'], extraction_transform=collector,
)
assert len(collector.sources) == 1
assert collector.sources[0].startswith('class Repo:')
assert generation.class_names == ['Repo']
```

The node-type check is Python-specific and intentionally excludes decorated or
nested class definitions. Adapt traversal to the requested language and scope;
do not assume all grammars use the same node kinds.

## Output Transforms and CLI Forwarding

`OutputTransform.transform(output: str, output_format: str) -> str` receives `text`,
`json`, `plantuml`, or `mermaid` after rendering, including empty output. It runs
once for the main document and once per partition; reports, metadata, destinations,
and filenames are unaffected. Returning an empty string does not request fallback.
Custom output is not reparsed or validated.

For a custom command, define your transform and use a main guard:

```python
from tskel.cli import main

if __name__ == '__main__':
    main(output_transform=TextHeader())
```

This excerpt assumes the `TextHeader` definition from `SKILL.md` is present or
imported in the command. Omitted `argv` uses process arguments; an explicit list
replaces them. Normal CLI help, saving, and errors remain available. Return-only
programs use `generate_from_args(args, output_transform=...)` instead.

Extension exceptions propagate rather than silently falling back. CLI argument
errors exit with code 2; configuration errors exit with code 1. Unexpected extension
failures remain errors. Explicit extension side effects, such as AST printing, can
produce output even during otherwise return-only library calls.

## Report Customization

Subclass `tskel.output.report.ReportBuilder` and override
`build(results: Iterable[ExtractionResult]) -> tuple[str, int, list[str], int]`.
Call `super().build(results)` once and adjust its report text while retaining file
count, class names, and total source bytes. The iterable may be one-shot.

Pass the instance to `create_generator(report_builder=...)` or `ContextGenerator`.
This keyword is not exposed by `generate_from_args()` or `tskel.cli.main()`.
See the runnable `examples/extends/output/custom_report.py`.

For example, change only the report heading while retaining aggregate values:

```python
from collections.abc import Iterable
from tskel import ExtractionResult, create_generator
from tskel.output.report import ReportBuilder

class ApplicationReport(ReportBuilder):
    """Add a heading to aggregate report text without changing metadata."""

    def build(self, results: Iterable[ExtractionResult]) -> tuple[str, int, list[str], int]:
        report, count, names, size = super().build(results)
        return '# Application report\n\n' + report, count, names, size

generation = create_generator(report_builder=ApplicationReport()).generate_with_report(
    ['examples/styles/repo.py'],
)
assert generation.report.startswith('# Application report\n\n')
assert generation.processed_file_count == 1
assert generation.class_names == ['Repo']
```

The heading is in `generation.report`, not `generation.document`. Report
customization does not change the CLI completion or file-summary wording.

## Complete Stage Replacement

Use existing constructor injection only when transforms cannot express the change.
Inspect the relevant constructor and contract before implementing a replacement.
`ContextGenerator` accepts collectors, processor factories, renderers, outline
formatters, notation, relation resolvers, and graph builders; `SourceAnalyzer`
accepts walkers, searchers, and structured/relation extractors.

| Rendering keyword on `ContextGenerator` | Contract |
| --- | --- |
| `outline_formatter` | `OutlineFormatter.format_body(...) -> list[str]` for default text bodies |
| `output_renderer` | `OutputRenderer.render(extracted, segment, partition_prefix)` for complete document and partition assembly |
| `diagram_notation` | `DiagramNotation.render(graph, links=(), overview=False)` for diagram syntax |

Renderers live in `tskel.renderers.text_output_renderer`, `.json_output_renderer`,
and `.diagram_output_renderer`. The renderer validates segmentation before source
discovery. Its `requires_structure` determines extraction needs for the default
processor, and `render()` consumes `(ExtractionResult, relative_path)` pairs and
returns document text and `PartitionDocument` values. It does not read source,
print, save, or aggregate reports. Output transforms run afterwards.

A supplied renderer is used directly; other rendering keywords configure default
renderer selection. Match it to `output_format` and ensure a custom processor
provides the required extraction data. `create_generator()` exposes transforms,
not these low-level renderer keywords. Diagram notation contracts and implementations
live in `tskel.output.diagram_notation`; graph construction remains separate.
