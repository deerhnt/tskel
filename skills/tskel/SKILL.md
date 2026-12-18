---
name: tskel
description: >-
  Generate compact code outlines, class diagrams (Mermaid/PlantUML), or HTML
  reports with tskel using tree-sitter, and configure settings, source filters,
  find_rules, comments, and relations.
---

# tskel

## Overview

`tskel` (or `python -m tskel.cli`) parses source files with tree-sitter—without
executing them—to generate compact text outlines (default) and Mermaid/PlantUML
class diagrams. Prefer the default text outline when inspecting code structure.

## When to Use

Use this skill when generating code outlines or class diagrams with `tskel`,
choosing CLI options, creating HTML reports, or configuring `tskel.yaml`
settings (`find_rules`, comments, relations, and source filters).

## Select inputs

Check the working directory and active settings before running. `--config=FILE`
loads an explicit settings file (YAML or JSON); otherwise `tskel` discovers only
`tskel.yaml` in the current working directory. Relative source and output paths
always resolve from the working directory, not the config file's directory.

Positional `paths` replace configured `paths` (pass the narrowest paths covering
the task). CLI `--include`, `--exclude`, `--match`, and `--regexp`/`-e` **append**
to configured lists. Patterns match `/`‑separated paths relative to each input root:

| Option | Use |
| --- | --- |
| `--include=PATTERN` | Case-sensitive wildcard inclusion (`fnmatchcase`). Quote patterns. **`*` matches `/`** (`*.py` matches root and nested files; `**/*.py` requires a `/` and misses root files). |
| `--exclude=REGEX` | Python regex exclusion (`re.search`). |
| `--match=TEXT` | Keep whole files whose class, method, global function, or comment/docstring text matches (ignores filenames and string literals). Plain text ignores case; `/REGEX/[i]` enables regex mode. Repeatable with OR semantics (e.g. multiple `--match` flags or `/ClassA\|ClassB/`). |
| `--match-relation[=MODE]` | Expand `--match` seed files by 1-hop class relations (`callee`, `caller`, `all`, or `callee,caller`; bare defaults to `all`) across `create_instance`, `call_instance`, `call_static`, `references`, and `inheritance`. Single-valued (last flag wins; overrides YAML `match_relation`), no-op without `--match`, stays within path-selected files, and keeps inline relation lines off unless `relation.enable: true`. Place bare `--match-relation` after positional paths or before `--`. |
| `--regexp=REGEX`, `-e REGEX` | Explicit content regex; repeatable with OR semantics. YAML equivalent: `regexps`. |
| `--gitignore=0` | Include gitignored paths during directory traversal (default `1`). Explicit file paths already bypass `.gitignore`. |
| `--lang=EXT` | Force one language by extension (`py`, `js`, `ts`, `tsx`, `php`, ...); otherwise inferred from file suffixes. |

## Select declaration detail

| Option | Use |
| --- | --- |
| `--public-only` | Limit class methods and constructors to public members. Top-level functions, constants, tags, and `find_rules` stay included. |
| `--comment=0` | Omit documentation comments (default `1`). Built-in `comment_tag` extraction and custom `find_rules` stay active unless disabled in config. |
| `--comment-scope=SCOPE` | Choose doc-comment scopes from `global`, `class`, `method`, or `all` (repeatable or comma-separated). |
| `--style=STYLE` | Signature syntax for outlines and diagrams (`auto`, `simple`, or an explicit language name). |

## Choose output

| Option | Use |
| --- | --- |
| `--format=text` | Compact text outline (default). |
| `--format=mermaid` | Mermaid `classDiagram` source. |
| `--format=plantuml` | PlantUML diagram source. |
| `--json` / `--format=json` | Optional schema-v2 JSON (mainly for `tskel-report` or scripts; `--detail=1..5`, default `5`). |
| `--output[=PATH]` | Bare `--output` / `--output=1` / `--output=true` writes the format default (`.tskel.txt`, `.tskel.mmd`, `.tskel.puml`, `.tskel.json`). Any other value (including `--output=0` or `--output=false`) is treated as a literal filename, **not** stdout. |
| `--segment[=MODE]` | Split saved text/diagram output by directory depth `0`–`5` or per source with `file` (bare `--segment` selects `1`). Auto-enables default file output. |

By default (`file: false` and neither `--output` nor `--segment`), output goes to
stdout (UTF-8) and status/errors go to stderr. If the active config sets `file`,
override with a config setting `file: false` when stdout is needed, and pass
`--format` explicitly to override a configured format.

## Examples

Run from the project root (adjust `--output` paths to avoid unintended overwrites):

```sh
# Inspect one file using the default text outline.
tskel examples/styles/repo.py

# Outline root and nested Python files, excluding tests and doc comments.
tskel examples --include='*.py' --exclude='(^|/)test_[^/]+\.py$' --comment=0

# Focus on specific classes (repeat --match for OR, or use /regex/) and expand 1-hop dependencies/callers.
tskel examples/match_relation/python --match="OrderService" --match="AuditLogger"
tskel examples/match_relation/python --match="OrderService" --match-relation=callee --comment=0
tskel examples/match_relation/python --match="OrderService" --match-relation=caller --comment=0
tskel examples/match_relation/python --match="OrderService" --match-relation --format=mermaid

# Generate a Mermaid class diagram of public class members.
tskel examples/styles/repo.py --format=mermaid --public-only

# Write a segmented text outline (index at .tskel.txt, partitions in .tskel/).
tskel examples --format=text --output --segment=1
```

## HTML reports

Convert `tskel --json` output into an interactive `report.html` with `tskel-report`.
For pipe usage, file input, and options, see [HTML reports](references/html-reports.md).

## Configuration, find rules, and relations

Inspect existing settings before editing, preserve unrelated keys, and verify changes on matching and nonmatching inputs.

- For `tskel.yaml` / `--config` loading, configuration keys and defaults, glob/regex selection, and `file`/`segment` behavior, see [Configuration and selection](references/configuration.md).
- For custom regex `find_rules`, `comment` / `comment_tag` settings, and `relation` dependency extraction, see [Source inspection, find rules, and relations](references/source-inspection.md).

