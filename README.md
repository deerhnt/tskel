# tskel

<div>

<a href="https://github.com/deerhnt/tskel/actions/workflows/lint.yml"><img alt="GitHub Actions build status (Lint)" src="https://github.com/deerhnt/tskel/workflows/Lint/badge.svg"></a>
<a href="https://codecov.io/gh/deerhnt/tskel"><img alt="Coverage" src="https://codecov.io/github/deerhnt/tskel/coverage.svg?branch=main"></a>
<img alt="PyPI - Status" src="https://img.shields.io/pypi/status/tskel">
<a href="https://github.com/deerhnt/tskel/blob/main/LICENSE.md"><img alt="License - MIT" src="https://img.shields.io/pypi/l/tskel.svg"></a>
<a href="https://pypi.org/project/tskel/"><img alt="Newest PyPI version" src="https://img.shields.io/pypi/v/tskel.svg"></a>
<a href="https://pypi.org/project/tskel/"><img alt="Number of PyPI downloads" src="https://img.shields.io/pypi/dm/tskel.svg"></a>
<img alt="GitHub code size in bytes" src="https://img.shields.io/github/languages/code-size/deerhnt/tskel">
<a href="https://pypi.org/project/tskel"><img alt="Supported Versions" src="https://img.shields.io/pypi/pyversions/tskel.svg"></a>
<a href="https://pypi.org/project/tskel/"><img alt="PyPI - Wheel" src="https://img.shields.io/pypi/wheel/tskel"></a>
<a href="https://socket.dev/pypi/package/tskel"><img alt="Socket.dev" src="https://img.shields.io/badge/Report-Socket.dev-7036fe?logo=socket&logoColor=white"></a>
<a href="https://tskel.deerh.workers.dev/"><img alt="tskel documentation" src="https://img.shields.io/badge/Docs-Website-73DC8C"></a>

</div>

![tskel logo](https://raw.githubusercontent.com/deerhnt/tskel/master/docs/assets/tskel_logo.png)

## Overview

**Generate code outlines, Mermaid/PlantUML class diagrams, and AI code context with Tree-sitter static analysis.**

tskel is a CLI tool that parses source ASTs with [tree-sitter](https://github.com/tree-sitter) without executing code,
producing compact declaration outlines, UML class diagrams, and structured JSON for code review and context engineering.
Output formats are text, JSON, PlantUML, and Mermaid (plus interactive HTML reports via `tskel-report`).

> The name `tskel` comes from "Tree-sitter Skeleton" and is pronounced "tee-ess-kel".

Supports C, C++, C#, CSS, Elixir, Go, HTML, Java, JavaScript, Kotlin, Lua, PHP, Python, Ruby, Rust, Scala, Swift, and
TypeScript. Its 19 handlers cover 26 source-file suffixes, including a separate TSX handler. See the
[language and suffix table](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#languages).

### What can I do with tskel?

Use tskel to review declarations, signatures, and selected source evidence.

- **Read a codebase's structure:** Extract classes, constants, functions, and method signatures without reading every
  implementation body.
- **Prepare code context:** Display a compact outline, save it as text, or use JSON output in another program.
- **Generate class diagrams:** Produce PlantUML or Mermaid source from selected declarations and their relationships.
- **Inspect selected source content:** Include documentation comments, TODO tags, and custom regex matches.
- **Extract related classes around a target:** Filter files by symbol or comment text with `--match`, and
  automatically include directly related callers, callees, and base classes with `--match-relation`.
- **Split large results:** Write an index and separate outlines grouped by directory with `--segment=1` or by source
  file with `--segment=file`.

## Installation

Install tskel with pip. Python **3.10 or later** is required.

```sh
pip install tskel
# Or: pip3 install tskel
```

Or install the CLI with uv:

```sh
uv tool install tskel
```

Check the installed command:

```sh
tskel --help
```

See [installation options](https://github.com/deerhnt/tskel/blob/master/docs/getting_started.md#installation) for
virtual environments, editable installs, and release wheels.

### Requirements and dependencies

| Requirement | Version |
| --- | --- |
| Python | 3.10 or later |
| Tree-sitter | 0.25.2 or later |
| Platform | Linux, Windows, macOS |

pip installs Tree-sitter and the 18 pinned grammar packages with tskel.

The `test` and `release` extras provide development tools. See the
[dependency details](https://github.com/deerhnt/tskel/blob/master/docs/getting_started.md#requirements-and-dependencies)
and [package configuration](https://github.com/deerhnt/tskel/blob/master/pyproject.toml).

## Getting started

### From source code to an outline

From the project directory, generate an outline for the sample Python file.

```sh
tskel examples/basic/sample.py
```

**Result:**

```text
class Calculator:
  const MAX_RETRIES: Final[int]

  __init__(self, repo: Repository, logger: Logger) -> None

  [property] repository(self) -> Repository

  [public, static] add(a: int, b: int) -> int

  [public, classmethod] add2(cls, a: int, b: int) -> int

  [public] multiply(self, a: int, b: int) -> int

  [protected] _reset(self) -> None
```

The outline retains declarations, types, and visibility without showing method bodies. This command omits documentation
comments to focus on signatures.

## Examples

Run the commands below from the project directory to see how tskel selects files, formats outlines, and reports source
evidence.

- Compare source and generated outlines by language.
  [Basic samples](https://github.com/deerhnt/tskel/blob/master/examples/basic/README.md) ·
  [Language examples](https://github.com/deerhnt/tskel/blob/master/docs/language_examples.md)
- Extend tskel with Python: explore parsing, generation, and custom transforms.
  [Python extension examples](https://github.com/deerhnt/tskel/blob/master/examples/extends/README.md)
- Browse sample projects, settings, and output by topic.
  [All examples](https://github.com/deerhnt/tskel/blob/master/docs/README.md#examples)

| Task | Command | Result |
| --- | --- | --- |
| Color a terminal outline | `tskel examples/styles/repo.py --color` | Colored source headings and declarations. Files, JSON, and diagrams remain plain. [Terminal colors](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#terminal-colors) |
| Select Python files | `tskel examples/styles --include='*.py' --comment=0 --quiet` | An outline of `repo.py`, without comments. [Input selection](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md) |
| Filter by source content | `tskel src --match="/service/i"` | Files with matching class, method, function, or comment text. [Content filters](https://github.com/deerhnt/tskel/blob/master/docs/configuration/content_filter.md) |
| Expand matched files by relations | `tskel examples/match_relation/python --match="OrderService" --match-relation` | Matched files plus 1-hop callee and caller class files. [Match relations](https://github.com/deerhnt/tskel/blob/master/docs/configuration/content_filter.md#expand-matched-files-with---match-relation) |
| Produce JSON | `tskel examples/styles/repo.py --json --quiet` | A JSON document whose `files` array contains `repo.py` and its `Repo` class. [JSON format](https://github.com/deerhnt/tskel/blob/master/docs/reports/json_format.md) |
| Produce a diagram | `tskel examples/styles/repo.py --format=mermaid --quiet` | Mermaid source beginning with `classDiagram`, containing `Repo`. Render it with a Mermaid viewer. [Diagram formats](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#choose-a-format-and-style) |
| Search source text | `tskel examples/find_rules/sample.py --config=examples/find_rules/settings.yaml --comment=0 --quiet` | Named sections such as `Audit Markers`, with matching lines and line numbers. [Find rules](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/find_rules.md) |
| Inspect relations | `tskel --config=examples/relations/settings.yaml --style=simple --quiet` | Declarations with relation evidence, including `Client` constructing `Cache`. [Relations](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/source_inspection.md#relations) |

## Configuration

Use the [CLI reference](https://github.com/deerhnt/tskel/blob/master/docs/configuration/cli.md) to select source paths,
filters, and languages.

The checkout's [tskel.yaml](https://github.com/deerhnt/tskel/blob/master/tskel.yaml) records the application defaults
and is loaded automatically when present in the current directory. CLI options override corresponding YAML settings;
path patterns are combined. The
[configuration reference](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#settings-reference)
documents each setting, defaults, precedence, and examples. See
[configuration workflows](https://github.com/deerhnt/tskel/blob/master/docs/configuration/workflows.md) for runnable
examples.

| Option | Purpose and guide |
| --- | --- |
| Source paths | Select one or more files or directories. See [input selection and configuration](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#select-files-and-settings). |
| `--lang=LANG` | Select a language by extension, such as `py`. See [languages](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#languages). |
| `--include=PATTERN` | Select paths with repeatable wildcard patterns. See [glob and regex selection](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#glob-and-regex-selection). |
| `--match=TEXT` or `--match=/REGEX/[i]` | Keep files with matching class, method, global function, or comment text. See [content filters](https://github.com/deerhnt/tskel/blob/master/docs/configuration/content_filter.md). |
| `--match-relation[=MODE]` | Expand `--match` results by 1-hop class relations (`callee`, `caller`, or `all`; bare defaults to `all`). See [match relations](https://github.com/deerhnt/tskel/blob/master/docs/configuration/content_filter.md#expand-matched-files-with---match-relation). |
| `--exclude=PATTERN` | Exclude paths with regular expressions. See [path filtering](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#filter-paths-and-comments). |
| `--gitignore[=BOOL]` | Enable or disable Gitignore filtering. See [path filtering](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#filter-paths-and-comments). |
| `--config=FILE` | Load a specific YAML or JSON settings file. See [configuration and precedence](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#select-files-and-settings). |

### Select a language

The [examples/styles](https://github.com/deerhnt/tskel/blob/master/examples/styles/README.md) directory contains both
Python and Java source. Select only the Python handler with `--lang=py`:

```sh
tskel examples/styles --lang=py --comment=0 --quiet
```

This produces the `repo.py` outline shown above without documentation comments; `repo.java` is omitted. Use
extension-style selectors such as `java`, `js`, or `tsx` for other languages. Without `--lang`, tskel selects handlers
from source-file suffixes. See
[language selection](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#languages) for the
full list.

### Focus on specific symbols and relations (`--match`, `--match-relation`)

In large codebases, outlining every file produces noisy output and wastes AI context tokens. `--match` and
`--match-relation` let you extract only the files relevant to a task:

- **Find targets without knowing file paths (`--match`):** Searches parsed class names, method names, global function
  names, comments, and docstrings—ignoring filenames and ordinary string literals that cause grep noise.
- **Inspect dependencies (`--match-relation=callee`):** Automatically includes files defining classes that the matched
  files instantiate, call, reference, or inherit from.
- **Assess change impact (`--match-relation=caller`):** Automatically includes files that use or inherit classes defined
  in the matched files.
- **Stay focused with 1-hop boundaries (`--match-relation` / `all`):** Pulls in direct callers and callees while
  excluding 2-hop transitive dependencies and unrelated files, keeping outlines and diagrams compact.

**Examples** (run from the project directory):

```sh
# Match multiple classes (repeat --match for OR, or use /regex/)
tskel examples/match_relation/python --match="OrderService" --match="AuditLogger"

# Include direct dependencies (callees + base classes; omits 2-hop db_client.py and unrelated.py)
tskel examples/match_relation/python --match="OrderService" --match-relation=callee --comment=0 --quiet

# Include both directions (callers + callees) as a focused Mermaid class diagram
tskel examples/match_relation/python --match="OrderService" --match-relation --format=mermaid --quiet
```

`--match` can be repeated (OR). `--match-relation` takes a single value (`callee`, `caller`, `all`, or `callee,caller`;
bare defaults to `all`).

See [content filters](https://github.com/deerhnt/tskel/blob/master/docs/configuration/content_filter.md) and
[runnable match-relation examples](https://github.com/deerhnt/tskel/blob/master/examples/match_relation/README.md) for
more commands, sample output, TypeScript, and YAML examples.

## Output formats

Display, save, or split declaration outlines and class diagrams, or export structured JSON.

See the [output formats guide](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md) and the
[JSON reference](https://github.com/deerhnt/tskel/blob/master/docs/reports/json_format.md).

| Option | Purpose and guide |
| --- | --- |
| `--json[=compact\|pretty]` | Select JSON output. Bare `--json` uses compact output; `--json=pretty` uses two-space indentation. |
| `--detail=LEVEL` | Choose JSON detail from 1 to 5 (default 5). [JSON detail levels](https://github.com/deerhnt/tskel/blob/master/docs/reports/json_format.md#detail-levels) |
| `--format=FORMAT` | Choose text, JSON, PlantUML, or Mermaid. See [output examples](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#choose-a-format-and-style) and [JSON outlines](https://github.com/deerhnt/tskel/blob/master/docs/reports/json_format.md). |
| `--output[=FILE]` | Save to the format's default filename or a specified file. See [save output](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#save-output). |
| `--segment[=MODE]` | Split saved text or diagrams by maximum directory depth (`0`–`5`) or by source file (`file`). Bare `--segment` selects `1`; `0` keeps one document. See [segmented output](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#split-a-large-result). |
| `--quiet` | Hide normal command messages and write summaries. See [quiet mode](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#hide-command-messages). |
| `--color` | Color text outlines on stdout and dim comments. See the [usage example](https://github.com/deerhnt/tskel/blob/master/README.md#display-a-colored-outline) and [terminal colors](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#terminal-colors). |
| `--style=STYLE` | Choose signature layout, such as `auto`, `simple`, or `python`. See [style examples](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#choose-a-format-and-style). |

### Display output without --output

`tskel examples/styles/repo.py` displays the outline on stdout.

**Result:**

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

**Result:**

```text
Completed generating the code outline.

Format: text
Style: auto
Source files: 1 files / 0.26 KB
Source path: examples/styles/repo.py
```

See
[output streams and exit status](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#output-streams-and-exit-status)
for redirection and pipelines.

### Display a colored outline

Add `--color` to highlight a text outline in the terminal:

```sh
tskel examples/styles/repo.py --color --quiet
```

![Colored terminal outline of Repo, showing its constant, constructor, static method, and comments](https://raw.githubusercontent.com/deerhnt/tskel/master/docs/assets/terminal-outline.png)

Headings, declarations, and comments use different colors. `--quiet` hides the completion summary. See
[terminal colors](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#terminal-colors) for the
palette and behavior when redirecting output.

### Save output with --output

Write the full outline to a file and see where it was saved.

```sh
tskel examples/styles/repo.py --output=context.txt
```

`context.txt` contains the same complete outline as display mode. Stdout now reports where the file was saved.

Use bare `--output` to select the format's default filename. See
[saving output](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#save-output) for filenames,
destination summaries, and overwrite behavior.

## Segmented output

Group outlines by directory, up to two levels deep:

```sh
tskel examples --format=text --segment=2
```

Files in shallower directories keep their own groups. Only files directly under the source base go into `_root.txt`.

**Result:**

```text
.tskel.txt               # Index with links and class names
.tskel/
  basic.txt              # Outline for examples/basic/
  extends/
    analysis.txt         # Outline for examples/extends/analysis/
  styles.txt             # Outline for examples/styles/
```

To write one outline per **source file** instead, run:

```sh
tskel examples --format=text --segment=file
```

This keeps each source's relative directory and appends the output extension to its full filename. For example,
`examples/basic/sample.py` becomes `.tskel/basic/sample.py.txt`.

Both commands write the default `.tskel.txt` index without `--output`. Add `--output=index.txt` to choose another index
name.

Text, PlantUML, and Mermaid support segmentation; JSON does not. See the
[segmentation guide](https://github.com/deerhnt/tskel/blob/master/docs/reports/output_formats.md#split-a-large-result)
for depth settings and YAML configuration.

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

For example, the **Find results** tab shows matched source lines grouped by file:

![Find results tab with audit markers, a debug call, and shared token matches](https://raw.githubusercontent.com/deerhnt/tskel/master/docs/assets/tskel-html-find-results.png)

See the [HTML report guide](https://github.com/deerhnt/tskel/blob/master/docs/reports/html_reports.md) for input,
output, and browser requirements.

## Source inspection

Include documentation comments, find matching source text, or inspect relations between declarations.

| Option | Purpose and guide |
| --- | --- |
| `--public-only` | Include public class methods and constructors. See the [public-member example](https://github.com/deerhnt/tskel/blob/master/docs/configuration/configuration.md#settings-reference). |
| `--comment[=BOOL]`, `--comment-scope=SCOPE` | Control documentation comments. See [comment examples](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/source_inspection.md#comments-and-tags). |

### Find Rules

Use YAML `find_rules` to add named regex searches to an outline.

The [Find Rules guide](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/find_rules.md) includes
settings and input/output examples;
[runnable examples](https://github.com/deerhnt/tskel/blob/master/examples/find_rules/README.md) show individual rules
and temporary disabling.

### Relations

Use the YAML `relation` section to include file and class dependency evidence.

Relations appear under their owning declarations. Construction and references default to on when relations are enabled.
Instance and static calls are opt-in. See
[relation settings](https://github.com/deerhnt/tskel/blob/master/docs/source_inspection/source_inspection.md#relations)
and the runnable [example and pattern guide](https://github.com/deerhnt/tskel/blob/master/examples/relations/README.md).

## Extend tskel with Python

Use tskel from Python to inspect syntax trees, generate outlines, or customize extraction and output.

- [Program Customization Overview](https://github.com/deerhnt/tskel/blob/master/docs/python/customization_overview.md):
  features and execution boundaries.
- [Python Integration](https://github.com/deerhnt/tskel/blob/master/docs/python/customize_python.md): native ASTs,
  analysis, generation, and examples.
- [Extension Customization](https://github.com/deerhnt/tskel/blob/master/docs/python/customize_extensions.md):
  extension points and runnable programs.

## Reference

- [Documentation Website](https://tskel.deerh.workers.dev/)
- [Documentation Index on GitHub](https://github.com/deerhnt/tskel/blob/master/docs/README.md)
- [tree-sitter](https://github.com/tree-sitter)

## Scope and limitations

- Extraction is syntax-based, not a compiler or full semantic analysis. Language-specific declaration coverage
  differs.
- Syntax errors can produce partial outlines. For strict input validation, check `parsed.tree.root_node.has_error`
  through the Python API.
- Relations describe selected source evidence, not a complete runtime call graph.
- JSON schema version 2 contains declarations, comments, search matches, and resolved relations. JSON source inputs
  and segmented JSON writes are not supported.
- Diagrams are source documents, not rendered images. Mermaid labelled namespaces require a renderer supporting
  Mermaid 11.15.0 or later.
- Outlines can include source comments, strings, and search results. Review generated output before sharing it with an
  external service.
- Version 0.90 is pre-1.0; do not assume future releases will keep every API or output detail unchanged.

## Skills

tskel includes two **Agent Skills** for AI coding tools such as **Claude Code**, **Codex**, and GitHub Copilot, helping
agents build compact code context and inspect codebases efficiently.

- `tskel` covers CLI options, configuration, source searches, diagrams, and HTML reports.
- `tskel-extend` covers Python integration, native Tree-sitter ASTs, and extension hooks.

See the [skills guide](https://github.com/deerhnt/tskel/blob/master/docs/skills.md) to choose and use a skill.

## License

Licensed under the [MIT License](https://github.com/deerhnt/tskel/blob/master/LICENSE).
