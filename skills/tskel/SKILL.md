---
name: tskel
description: >-
  Run tskel to generate code outlines, JSON structures, class diagrams, or HTML
  reports, and configure YAML/JSON settings, source filters, find_rules,
  comments, and relations.
---

# tskel Outlines, Diagrams, and Configuration

## Overview

Run `tskel` (or `python -m tskel.cli`) to parse source files with tree-sitter
and generate compact text outlines, structured JSON, or Mermaid and PlantUML
class diagrams without executing source code. Configure reusable YAML/JSON
settings, regex `find_rules`, comment/tag extraction, and dependency relations.

## When to Use

Use this skill when running `tskel`, choosing CLI options, interpreting text/JSON
outlines or diagrams, generating HTML reports, or creating and updating `tskel`
YAML/JSON configuration and `find_rules`.

## Select inputs

Check the working directory and active settings before running. `--config=FILE`
loads an explicit YAML or JSON settings file; otherwise `tskel` discovers only
`tskel.yaml` in the current working directory. Relative source and output paths
always resolve from the working directory, not the config file's directory.

Positional `paths` replace configured `paths` (pass the narrowest paths covering
the task). CLI `--glob`, `--filter`, and `--exclude` **append** to configured
lists. Patterns match `/`‑separated paths relative to each input root:

| Option | Use |
| --- | --- |
| `--glob=PATTERN` | Case-sensitive wildcard inclusion (`fnmatchcase`). Quote patterns. **`*` matches `/`** (`*.py` matches root and nested files; `**/*.py` requires a `/` and misses root files). |
| `--filter=REGEX` | Python regex inclusion (`re.search`). When both `--glob` and `--filter` are non-empty, paths must match **both** groups; non-empty `--filter` bypasses built-in and configured exclusions. |
| `--exclude=REGEX` | Python regex exclusion when no `--filter` is active (`--glob` alone does not bypass exclusions). |
| `--gitignore=0` | Include gitignored paths during directory traversal (default `1`). Explicit file inputs match by basename and already bypass `.gitignore`. |
| `--lang=EXT` | Force one language handler by extension (`py`, `js`, `ts`, `tsx`, `php`, ...); otherwise inferred from file suffixes. |

## Select declaration detail

| Option | Use |
| --- | --- |
| `--public-only` | Restrict class methods and constructors to public members (`--public_only` is equivalent). Top-level functions, constants, tags, and `find_rules` stay included. |
| `--comment=0` | Omit documentation comments (default `1`). Built-in `comment_tag` extraction and custom `find_rules` remain active unless disabled in config. |
| `--comment_scope=SCOPE` | Choose documentation scopes from `global`, `class`, `method`, or `all` (repeat the flag or pass comma-separated values on CLI). |
| `--style=STYLE` | Signature syntax for text outlines and diagrams (`auto` follows each parser; `simple` uses language-neutral syntax; or an explicit language name). Does not alter JSON fields. |

## Choose output

| Option | Use |
| --- | --- |
| `--format=text` | Text outline (default when settings do not select another format). |
| `--format=mermaid` | Mermaid `classDiagram` source. |
| `--format=plantuml` | PlantUML diagram source. |
| `--json`, `--json=pretty`, `--format=json` | Schema-v2 JSON (`--json` / `--json=compact` is compact; `--json=pretty` and `--format=json` indent by 2 spaces). |
| `--json_level=LEVEL` | JSON detail tier `1`–`5` (`--json-level` equivalent, default `5`): `1`–`2` declaration names/kinds, `3`–`4` members/visibility/signatures/inheritance, `5` excerpts/spans/comments/tags/`find_results`/`relations`. |
| `--file[=PATH]` | Bare `--file`, `--file=1`, or `--file=true` saves to the format default (`.tskel.txt`, `.tskel.json`, `.tskel.puml`, `.tskel.mmd`). Other values (including `--file=0` or `--file=false`) are literal filenames, **not** stdout switches. |
| `--segment[=N]` | Split saved text/diagram output by directory depth `0`–`5` (bare `--segment` selects `1`, writing partitions under `.tskel/`). Auto-enables default file output; unsupported for `format: json` when `N > 0`. |
| `--quiet` | Suppress stderr status logs and stdout file-write summaries while keeping generated output and errors. |

In display mode (default when `file: false` and neither `--file` nor `--segment`
is passed), read UTF-8 output from stdout and status/errors from stderr. If the
selected config sets `file`, use or create a config with `file: false` when
stdout output is needed, and pass `--format` explicitly when overriding a
configured format.

## Examples

Run from the project root (adapt `--file` destinations to avoid unintended
overwrites):

```sh
# Inspect one file using the default text outline.
tskel examples/styles/repo.py

# Select all root and nested Python files, excluding tests, without comments.
tskel examples --glob='*.py' --exclude='(^|/)test_[^/]+\.py$' --comment=0 --quiet

# Produce compact level-3 JSON (classes, members, signatures, without excerpts).
tskel examples/styles/repo.py --json --json_level=3 --quiet

# Generate a Mermaid class diagram of public class members.
tskel examples/styles/repo.py --format=mermaid --public-only --quiet

# Write a segmented text outline (index at .tskel.txt, partitions in .tskel/).
tskel examples --format=text --file --segment=1
```

## HTML reports

Convert `tskel --json` output into an interactive `report.html` using `tskel-report` (or `python -m tskel_report`).
For pipe usage, saved-JSON input, and JSON level guidance, see [HTML reports](references/html-reports.md).

## Configuration, find rules, and relations

Inspect existing YAML/JSON settings before editing, preserve unrelated keys, and verify changes on matching and nonmatching inputs.

- For `tskel.yaml` / `--config` loading, all configuration keys and defaults, glob/regex selection rules, and `file`/`segment` behavior, see [Configuration and selection](references/configuration.md).
- For custom regex `find_rules`, `comment` / `comment_tag` settings, and `relation` dependency extraction, see [Source inspection, find rules, and relations](references/source-inspection.md).
