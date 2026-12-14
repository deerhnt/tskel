# Python Integration

## Reuse an Existing Tree

```python
from tskel import ParsedSource, SourceAnalyzer, create_handler

source = b'class Repo:\n    def save(self):\n        pass\n'
handler = create_handler('py')
tree = handler.get_parser().parse(source)
parsed = ParsedSource(source=source, tree=tree, handler=handler)
result = SourceAnalyzer(handler, extract_structure=True).analyze(
    parsed, source_name='buffer.py',
)
print(result.structure.class_names)
```

The result includes `Repo`. Analysis reads no file and does not parse again.
Use the same handler instance in `ParsedSource` and `SourceAnalyzer`; a mismatch
raises `ValueError`. Supply the original bytes; tskel does not verify that an
arbitrary tree matches them. Do not mutate the tree during analysis. Concurrent
tree editing and parser sharing have no supported safety contract.

`extract_structure=True` populates detached declarations in `result.structure`;
these are values, not native nodes. Relations need explicit relation settings.
For one file, use `FileProcessor(handler, extract_structure=True).process(path)`.

For individual stages, `AstWalker(handler).walk_with_metadata(root, source)`
returns rendered declarations, `StructureExtractor(handler, comment_types=set())`
extracts detached declarations, and
`tskel.relation.relation_extractor.RelationExtractor(handler)` extracts relation
evidence. The latter two use `.extract(root, source)`. Relation evidence is not
itself a resolved project graph. A handler's `parse_function(node, source)` returns
a member declaration for a recognized function; use `is_function_node(node)` first.

## Generate and Consume Results

```python
from tskel import GeneratorConfig, create_generator

generator = create_generator(GeneratorConfig(format='json', enable_comment=False))
generation = generator.generate_with_report(['examples/basic/sample.py'])
print(generation.document)
print(generation.class_names)
```

`generate(paths)` returns a string. `generate_with_report(paths)` returns a
`GenerationResult` containing `document`, `report`, `processed_file_count`,
`class_names`, `total_size_bytes`, and `partitions`. Each `PartitionDocument`
contains `relative_path`, `document`, and `class_names`. Byte totals measure input
source, not rendered output. The JSON document is still a string: decode it with
`json.loads`. Each file includes metadata and structured declarations.
Set `GeneratorConfig(format="json", json_level=3)` for declaration details,
or use the default level 5 for source excerpts, comments, and relations.

`create_generator(config)` does not discover configuration or execute `config.paths`,
`config.file`, or `config.segment`. Pass paths and segmentation explicitly. Factory
defaults follow `GeneratorConfig`, including enabled documentation comments;
direct `ContextGenerator` construction disables those comments by default.

For segmented text or diagram output, build a generator for that format and request
`generate_with_report(paths, segment=Segment.DEPTH_1, partition_prefix='parts')`,
then explicitly write `generation.document` as the index and each partition under
`parts/<relative_path>`. Create parent directories and preserve the link layout.
Writes overwrite matching destinations. Import `Segment` from `tskel` and use
`NONE`, `DEPTH_1` through `DEPTH_5`, or `FILE`. JSON segmented generation
raises `ValueError`.

## Reuse CLI Options

`generate_from_args(['examples/basic/sample.py', '--json'])` loads configuration
and generates results without printing, saving, or exiting. Arguments are a list
without an executable name, not a shell string. Paths use the working directory.
`parse_configuration(args)` returns settings without generating; do not call both
unless two configuration reads are intended.

Both use the CLI's discovery and precedence rules: explicit `--config` selects a
file; otherwise only `tskel.yaml` in the working directory is discovered. YAML and
JSON objects can be selected explicitly. CLI values override settings; glob,
filter, and exclusion lists append. `--output` affects effective segmentation and
partition links even though `generate_from_args()` does not write. Explicit
`--segment` selects default file output when needed and prepares partitions.
YAML segmentation alone does not enable file output. Use `tskel.cli.main(argv)` for normal display or saving.

Argument errors raise `argparse.ArgumentError`; configuration errors raise
`tskel.configuration.ConfigurationError`. Help raises `tskel.CliHelpRequested`
with `help_text`. These library calls do not print help or exit. File errors remain
exceptions. Native syntax errors must be checked through `root_node.has_error`.

## Runnable Examples

From the installed checkout's project directory:

```sh
python examples/extends/parsing/inspect_tree.py
python examples/extends/analysis/reuse_parsed_tree.py
python examples/extends/output/generate_with_config.py
```

Inspect `examples/extends/parsing/`, `examples/extends/analysis/`, and
`examples/extends/output/` for the relevant program. Examples have main guards;
importing them performs no parsing, printing, or saving.
