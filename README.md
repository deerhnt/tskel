# tskel

![tskel logo](https://raw.githubusercontent.com/deerhnt/tskel/master/docs/assets/tskel_logo.png)

## Overview

tskel generates declaration outlines and class diagrams for code review and LLM context.

It parses source files with tree-sitter without executing them. Output formats
are text, JSON, PlantUML, and Mermaid.

> The name `tskel` comes from "Tree-sitter Skeleton" and is pronounced "tee-ess-kel".

Supports C, C++, C#, CSS, Elixir, Go, HTML, Java, JavaScript, Kotlin, Lua,
PHP, Python, Ruby, Rust, Scala, Swift, and TypeScript. Its 19 handlers cover
26 source-file suffixes, including a separate TSX handler. See the
[language and suffix table](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#languages).

### What can I do with tskel?

Use tskel to review declarations, signatures, and selected source evidence.

- **Read a codebase's structure:** Extract classes, constants, functions, and
  method signatures without reading every implementation body.
- **Prepare code context:** Display a compact outline, save it as text, or use
  JSON output in another program.
- **Generate class diagrams:** Produce PlantUML or Mermaid source from selected
  declarations and their relationships.
- **Inspect selected source content:** Include documentation comments, TODO
  tags, and custom regex matches.
- **Split large results:** Write an index and separate outlines grouped by
  directory with `--file --segment=1`.

## Installation

Install from the project directory in a Git checkout or extracted source archive.
Python **3.10 or later** is required.

```sh
python -m pip install .
tskel --help
```

See [installation options](https://github.com/deerhnt/tskel/blob/master/docs/getting_started.md#installation) for virtual
environments, editable installs, and release wheels.

### Requirements and dependencies

| Requirement | Version |
| --- | --- |
| Python | 3.10 or later |
| Tree-sitter | 0.25.2 or later |

pip installs Tree-sitter and the 18 pinned grammar packages with tskel.

The `test` and `release` extras provide development tools. See the
[dependency details](https://github.com/deerhnt/tskel/blob/master/docs/getting_started.md#requirements-and-dependencies)
and [package configuration](https://github.com/deerhnt/tskel/blob/master/pyproject.toml).

## Getting started

### From source code to an outline

From the project directory, generate an outline for the sample class.

```sh
tskel examples/styles/repo.py
```

The outline retains declarations, types, and documentation comments.
See the [output from this command](https://github.com/deerhnt/tskel/blob/master/README.md#display-output-without---file) below.

## Examples

Run the commands below from the project directory to see how tskel selects
files, formats outlines, and reports source evidence.

- Compare source and generated outlines by language. [Basic samples](https://github.com/deerhnt/tskel/blob/master/examples/basic/README.md) · [Language examples](https://github.com/deerhnt/tskel/blob/master/docs/language_examples.md)
- Try parsing, generation, and customization from Python. [Python examples](https://github.com/deerhnt/tskel/blob/master/examples/extends/README.md)
- Browse sample projects, settings, and output by topic. [All examples](https://github.com/deerhnt/tskel/blob/master/docs/README.md#examples)

| Task | Command | Result |
| --- | --- | --- |
| Color a terminal outline | `tskel examples/styles/repo.py --color` | Colored source headings and declarations. Files, JSON, and diagrams remain plain. [Terminal colors](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#terminal-colors) |
| Select Python files | `tskel examples/styles --glob='*.py' --comment=0 --quiet` | An outline of `repo.py`, without comments. [Input selection](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md) |
| Produce JSON | `tskel examples/styles/repo.py --json --quiet` | A JSON document whose `files` array contains `repo.py` and its `Repo` class. [JSON format](https://github.com/deerhnt/tskel/blob/master/docs/reports/json_format.md) |
| Produce a diagram | `tskel examples/styles/repo.py --format=mermaid --quiet` | Mermaid source beginning with `classDiagram`, containing `Repo`. Render it with a Mermaid viewer. [Diagram formats](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#choose-a-format-and-style) |
| Search source text | `tskel examples/find_rules/sample.py --config=examples/find_rules/settings.yaml --comment=0 --quiet` | Named sections such as `Audit Markers`, with matching lines and line numbers. [Find rules](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/find_rules.md) |
| Inspect relations | `tskel --config=examples/relations/settings.yaml --style=simple --quiet` | Declarations with relation evidence, including `Client` constructing `Cache`. [Relations](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/source_inspection.md#relations) |

## Configuration

Use the [CLI reference](https://github.com/deerhnt/tskel/blob/master/docs/configuration/cli.md) to select source paths, filters, and languages.

The checkout's [tskel.yaml](https://github.com/deerhnt/tskel/blob/master/tskel.yaml) records the application defaults and is
loaded automatically when present in the current directory. CLI options override
corresponding YAML settings; path patterns are combined. The
[configuration reference](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#settings-reference) documents
each setting, defaults, precedence, and examples. See [configuration workflows](https://github.com/deerhnt/tskel/blob/master/docs/configuration/workflows.md) for runnable examples.

| Option | Purpose and guide |
| --- | --- |
| Source paths | Select one or more files or directories. See [input selection and configuration](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#select-files-and-settings). |
| `--lang=LANG` | Select a language by extension, such as `py`. See [languages](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#languages). |
| `--glob=PATTERN` | Select paths with repeatable wildcard patterns before regex filters. See [glob and regex selection](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#glob-and-regex-selection). |
| `--filter=PATTERN`, `--exclude=PATTERN` | Include or exclude paths with regular expressions. See [path filtering](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#filter-paths-and-comments). |
| `--gitignore[=BOOL]` | Enable or disable Gitignore filtering. See [path filtering](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#filter-paths-and-comments). |
| `--config=FILE` | Load a specific YAML or JSON settings file. See [configuration and precedence](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#select-files-and-settings). |

### Select a language

The [examples/styles](https://github.com/deerhnt/tskel/blob/master/examples/styles/README.md) directory contains both Python
and Java source. Select only the Python handler with `--lang=py`:

```sh
tskel examples/styles --lang=py --comment=0 --quiet
```

This produces the `repo.py` outline shown above without documentation comments;
`repo.java` is omitted. Use
extension-style selectors such as `java`, `js`, or `tsx` for other languages.
Without `--lang`, tskel selects handlers from source-file suffixes. See
[language selection](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#languages) for the full list.

## Output formats

Display, save, or split declaration outlines and class diagrams, or export structured JSON.

See the [output formats guide](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md) and the [JSON reference](https://github.com/deerhnt/tskel/blob/master/docs/reports/json_format.md).

| Option | Purpose and guide |
| --- | --- |
| `--json[=compact\|pretty]` | Select JSON output. Bare `--json` uses compact output; `--json=pretty` uses two-space indentation. |
| `--json_level=LEVEL` | Choose JSON detail from 1 to 5 (default 5). Also accepts `--json-level`. [JSON detail levels](https://github.com/deerhnt/tskel/blob/master/docs/reports/json_format.md#detail-levels) |
| `--format=FORMAT` | Choose text, JSON, PlantUML, or Mermaid. See [output examples](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#choose-a-format-and-style) and [JSON outlines](https://github.com/deerhnt/tskel/blob/master/docs/reports/json_format.md). |
| `--file[=FILE]` | Save to the format's default filename or a specified file. See [save output](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#save-output). |
| `--segment[=N]` | Split text or diagram file output by directory depth. See [segmented output and its index](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#split-a-large-result). |
| `--quiet` | Hide normal command messages and write summaries. See [quiet mode](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#hide-command-messages). |
| `--color` | Color text outlines on stdout and dim comments. See the [usage example](https://github.com/deerhnt/tskel/blob/master/README.md#display-a-colored-outline) and [terminal colors](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#terminal-colors). |
| `--style=STYLE` | Choose signature layout, such as `auto`, `simple`, or `python`. See [style examples](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#choose-a-format-and-style). |

### Display output without --file

`tskel examples/styles/repo.py` displays the outline on stdout.

```text
## repo.py

# Python style example without executing application code.
# Store a value.
class Repo:
  LIMIT: int

  def __init__(self, value: int):

  @staticmethod
  def label(value: int) -> str:
```

The operation summary goes to stderr and no file is created.

```text
Completed generating the code outline.

Format: text
Style: auto
Source files: 1 files / 0.26 KB
Source path: examples/styles/repo.py
```

See [output streams and exit status](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#output-streams-and-exit-status) for redirection and pipelines.

### Display a colored outline

Add `--color` to highlight a text outline in the terminal:

```sh
tskel examples/styles/repo.py --color
```

Headings, declarations, and comments are highlighted in different styles.
See [terminal colors](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#terminal-colors) for the palette
and behavior when redirecting output.

### Save output with --file

Write the full outline to a file and see where it was saved.

```sh
tskel examples/styles/repo.py --file=context.txt
```

`context.txt` contains the same complete outline as display mode. Stdout now
reports where the file was saved.

Use bare `--file` to select the format's default filename. See
[saving output](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#save-output) for filenames,
destination summaries, and overwrite behavior.

## Segmented output

```sh
tskel examples --format=text --file --segment=1
```

The command groups files by the first directory level under `examples/`.
The output includes these paths.

```text
.tskel.txt          # Index with links and class names
.tskel/
  basic.txt        # Outline for examples/basic/
  styles.txt       # Outline for examples/styles/
```

The index lists `Repo` under the link to `.tskel/styles.txt`. Follow the link
to read the declarations from that directory.

Text, PlantUML, and Mermaid support segmentation.
See the [segmentation guide](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#split-a-large-result) for depth settings and YAML configuration.

## HTML reports

`tskel-report` turns JSON into a browsable HTML report for declarations, search results, and relations.

Pipe JSON directly into the converter to write `report.html` in the working directory.

```sh
tskel examples/ --json | tskel-report
```

Convert a saved JSON document and choose an output filename and report title:

```sh
tskel-report outline.json --output=source-report.html --title="My project"
```

See the [HTML report guide](https://github.com/deerhnt/tskel/blob/master/docs/reports/html_reports.md) for input,
output, and browser requirements.

## Source inspection

Include documentation comments, find matching source text, or inspect relations between declarations.

| Option | Purpose and guide |
| --- | --- |
| `--public-only` | Include public class methods and constructors. See the [public-member example](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#settings-reference). |
| `--comment[=BOOL]`, `--comment_scope=SCOPE` | Control documentation comments. See [comment examples](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/source_inspection.md#comments-and-tags). |

### Find Rules

Use YAML `find_rules` to add named regex searches to an outline.

The [Find Rules guide](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/find_rules.md) includes settings and input/output
examples; [runnable examples](https://github.com/deerhnt/tskel/blob/master/examples/find_rules/README.md) show individual
rules and temporary disabling.

### Relations

Use the YAML `relation` section to include file and class dependency evidence.

Relations appear under their owning declarations. Construction and references
default to on when relations are enabled. Instance and static calls
are opt-in.
See [relation settings](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/source_inspection.md#relations) and the runnable
[example and pattern guide](https://github.com/deerhnt/tskel/blob/master/examples/relations/README.md).

## Python integration and customization

Use tskel from Python to inspect syntax trees, generate outlines, or customize extraction and output.

- [Program Customization Overview](https://github.com/deerhnt/tskel/blob/master/docs/python/customization_overview.md): features and execution boundaries.
- [Python Integration](https://github.com/deerhnt/tskel/blob/master/docs/python/customize_python.md): native ASTs, analysis, generation, and examples.
- [Extension Customization](https://github.com/deerhnt/tskel/blob/master/docs/python/customize_extensions.md): extension points and runnable programs.

## Guides

Browse the complete set of topic guides and examples in the [documentation index](https://github.com/deerhnt/tskel/blob/master/docs/README.md).

## Scope and limitations

- Extraction is syntax-based, not a compiler or full semantic analysis.
  Language-specific declaration coverage differs.
- Syntax errors can produce partial outlines. For strict input validation,
  check `parsed.tree.root_node.has_error` through the Python API.
- Relations describe selected source evidence, not a complete runtime call graph.
- JSON schema version 2 contains declarations, comments, search matches, and resolved relations. JSON source inputs and
  segmented JSON writes are not supported.
- Diagrams are source documents, not rendered images. Mermaid labelled namespaces
  require a renderer supporting Mermaid 11.15.0 or later.
- Outlines can include source comments, strings, and search results. Review
  generated output before sharing it with an external service.
- Version 0.90 is pre-1.0; do not assume future releases will keep every API or
  output detail unchanged.

## Skills

The bundled skills give coding assistants task-specific instructions for using tskel.
`tskel` covers CLI options, configuration, source searches, and reports.
`tskel-extend` covers Python integration, native syntax trees, and extension hooks.
See the [skills guide](https://github.com/deerhnt/tskel/blob/master/docs/skills.md) to choose and use a skill.

## License

Licensed under the [MIT License](https://github.com/deerhnt/tskel/blob/master/LICENSE).
