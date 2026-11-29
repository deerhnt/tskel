# Program Customization Overview

[Documentation](../README.md) / Program Customization Overview

tskel parses source code with tree-sitter and produces text or JSON outlines,
PlantUML, or Mermaid. You can customize settings, use parsed trees from Python, or inject
small extensions into the standard pipeline. Analyzed source code is not executed.

## Guides

For a task-focused workflow with bundled API guidance, use the
[tskel extension skill](../../skills/tskel-extend/SKILL.md).
For standard operation, settings, or `find_rules`, use the
[tskel skill](../../skills/tskel/SKILL.md).

| Guide | Use it when you want to... |
| --- | --- |
| [Python Integration](customize_python.md) | Import tskel, inspect native ASTs, reuse an existing tree, or generate output in Python. |
| [Extensions](customize_extensions.md) | Inspect ASTs during generation, collect application data, change extracted values, or customize output and reports. |

## Setup

The package requires Python 3.10 or later. From a repository checkout:

```sh
python -m pip install -e ".[test]"
tskel --help
```

This installs runtime dependencies plus the tools needed for tests. See
[Requirements and dependencies](../../README.md#requirements-and-dependencies)
for package version requirements; a normal installation does not need the test extra.

All commands in these guides run from the `tskel` project directory. Source and
destination paths use forward slashes. The runnable examples are in the
repository; installing the package does not install them as CLI commands.

## Features and customization choices

| Feature | Interface | Example location |
| --- | --- | --- |
| Choose how much detail JSON includes | `--json_level` or `json_level` in settings | [JSON detail levels](../reports/json_format.md#detail-levels) |
| Select language, signature style, and text/JSON/diagram format | CLI options or `GeneratorConfig` | [Style examples](../../examples/styles/README.md) |
| Select paths with glob, regex, exclusions, and Gitignore | `--glob`, `--filter`, or YAML settings | [Configuration guide](../configuration/configuration.md#glob-and-regex-selection) |
| Control documentation comments, built-in tags, and custom searches | YAML settings and available CLI overrides | [Rule settings](../../examples/basic/tskel_rules.yaml) |
| Include inheritance and optional dependency evidence | Format and relation settings | [Relation examples](../../examples/relations/README.md) |
| Inspect native trees, nodes, byte ranges, and function signatures | `create_handler()`, `parse_source()`, and handler methods | [Parsing examples](../../examples/extends/parsing/README.md) |
| Analyze caller-owned trees without another parse | `ParsedSource` and `SourceAnalyzer` | [Analysis examples](../../examples/extends/analysis/README.md) |
| Generate output and consume metadata in Python | `create_generator()` | [Output examples](../../examples/extends/output/README.md) |
| Reuse CLI options from another program | `generate_from_args()`, `parse_configuration()`, or `tskel.cli.main()` | [CLI forwarding example](../../examples/extends/extensions/forward_cli_options.py) |
| Inspect ASTs or customize extracted values | `ExtractionTransform` | [Extension examples](../../examples/extends/extensions/README.md) |
| Change rendered output before display or saving | `OutputTransform` | [Output transform example](../../examples/extends/extensions/custom_output.py) |
| Customize aggregate report text | `create_generator(report_builder=...)` | [Report example](../../examples/extends/output/custom_report.py) |
| Save returned output and partitions using your own storage policy | `GenerationResult` and `PartitionDocument` | [Partition saving example](../../examples/extends/output/save_partitions.py) |

Use settings when the standard behavior already supports the change. Use native
analysis for access to trees and nodes. Use a transform to customize an existing
pipeline stage without replacing its orchestration.

## Configure standard behavior

```sh
tskel examples/basic/sample.py --config=examples/basic/tskel.yaml --comment=0
tskel examples/basic/sample.py --config=examples/basic/tskel.yaml --format=mermaid
tskel examples/basic/sample.py --config=examples/basic/tskel.yaml --file=context.txt

tskel examples/styles --glob='*.py'
```

The CLI displays output by default. Bare `--file` or `--file=1` selects the format's
default filename. `--file=context.txt` selects a filename. Defaults are `.tskel.txt`
for text, `.tskel.json` for JSON,
`.tskel.puml` for PlantUML, and `.tskel.mmd` for Mermaid. Explicit `--segment`
also selects default file output when needed, including `--segment=0`; an existing
destination is preserved. YAML `segment` alone does not enable saving. See
[segmentation](../reports/output_formats.md#split-a-large-result) for examples.

Here is a minimal YAML configuration:

```yaml
paths: [examples/basic/sample.py]
lang: py
format: text
style: auto
file: false
globs: []
public_only: true
comment:
  enable: false
```

Pass it with `--config=settings.yaml`. Without `--config`, argument-based calls
look for `tskel.yaml` in the current working directory. Explicit CLI values
override YAML; glob, filter, and exclusion patterns are appended in YAML-then-CLI order.
Relative paths start from the working directory, not the YAML file's directory.
Use YAML `globs` or repeatable `--glob` for wildcard selection before regex
filters. `*.py` matches root and nested Python paths because `*` includes `/`.
See [glob and regex selection](../configuration/configuration.md#glob-and-regex-selection).
See the [configuration guide](../configuration/configuration.md) for more settings.

## Choose the right execution boundary

| Interface | Reads configuration | Reads/parses source | Prints or saves |
| --- | --- | --- | --- |
| `parse_source(source, handler)` | No | Parses the supplied bytes | No |
| `SourceAnalyzer.analyze(parsed)` | No | Neither; uses the supplied tree | No |
| `create_generator(config)` | No | Not during construction | No |
| `generator.generate_with_report(paths)` | No YAML discovery | Yes | No |
| `parse_configuration(args)` | Yes, when applicable | No | No |
| `generate_from_args(args)` | Yes, when applicable | Yes | No |
| `tskel.cli.main(argv)` | Yes, when applicable | Yes | Displays or saves |

These are standard library behaviors. An injected extension can explicitly
perform its own output, as the native AST printing example does.

`generate_from_args()` accepts `--file` without saving. Explicit `--segment` also
resolves a default file destination when needed. These options control segmentation
and partition-link preparation, but this API prints neither notices nor results. Use
`tskel.cli.main()` for normal CLI saving, or save returned data yourself.

## Runnable command examples

The [example index](../../examples/extends/README.md) groups runnable programs by task:

- `examples/extends/parsing/`: native AST inspection, function signatures, and syntax errors.
- `examples/extends/analysis/`: existing-tree reuse and file-based structure extraction.
- `examples/extends/output/`: generation, explicit configuration, reports, and partition saving.
- `examples/extends/extensions/`: CLI forwarding, AST output, class/function collection, and transforms.

```sh
python examples/extends/parsing/inspect_tree.py
python examples/extends/analysis/reuse_parsed_tree.py
python examples/extends/output/custom_report.py
python examples/extends/extensions/print_ast.py examples/basic/sample.py --config=examples/basic/tskel.yaml
```

Programs have main guards, so importing them does not run analysis or output.
Analyzed source fixtures remain separate in `examples/basic/` and `tests/testdata/code/`.

## Verify a customization

Install the package before running its public contract and example tests:

```sh
python -m pytest tests/extend_test -q -m "detailed or not detailed"
python -m pytest -q -m "detailed or not detailed"
```

The complete suite includes both internal regression tests and public access tests.
See [the testing guide](../../TESTING.md) for additional checks.
