# Configuration and Source Selection

Configure source paths, selection patterns, output formats, file saving, and
directory segmentation in `tskel` YAML or JSON settings files. Inspect existing
settings first and preserve values outside the requested change.

## Loading, discovery, and precedence

- **Discovery:** Without `--config`, `tskel` loads `tskel.yaml` in the current
  working directory if present; JSON settings are never auto-discovered.
- **Explicit `--config=FILE`:** Loads a YAML mapping or a JSON object through
  `yaml.safe_load()`. Unknown keys or invalid value types raise a configuration
  error before any output is written.
- **Path base:** Relative `paths`, `file`, and `segment_dir` values always
  resolve from the **current working directory**, not from the settings file's
  directory. Multiple inputs must share a filesystem root and use their common
  ancestor as the output base.
- **Precedence:** Positional CLI `paths` replace configured `paths` (default
  `["./"]` when both are omitted). Explicit scalar CLI flags override YAML/JSON
  values. CLI `--glob`, `--filter`, and `--exclude` **append** to configured
  lists in YAML-then-CLI order.
- **JSON boundaries:** JSON configuration is distinct from `format: json`
  output and does **not** add a JSON source-file parser.

Equivalent YAML and JSON configurations for display-only level-3 JSON outlines:

```yaml
paths: [examples/styles]
globs: ['*.py']
file: false
format: json
json_level: 3
```

```json
{
  "paths": ["examples/styles"],
  "globs": ["*.py"],
  "file": false,
  "format": "json",
  "json_level": 3
}
```

Save either as `settings.yaml` or `settings.json` and verify from the project
root (`tskel --config=settings.yaml`): stdout emits a schema-v2 JSON document
containing `repo.py` with `"Repo"` in `class_names`. Successful config parsing
alone does not prove filters match intended files—always verify with a run.

## Settings reference

Omit keys that can stay at their defaults. Use real YAML/JSON booleans and
integers (`true`, `false`, `null`, `0`–`5`), never quoted strings for booleans.

| Setting | CLI override | Default | Accepted values and behavior |
| --- | --- | --- | --- |
| `paths` | `paths ...` | `["./"]` | Non-empty list of non-blank files or directories; CLI paths replace this list. |
| `format` | `--format`, `--json[=compact\|pretty]` | `"text"` | `"text"`, `"json"`, `"plantuml"`, or `"mermaid"`. |
| `title` | — | omitted | Non-empty string adding a text report heading and `meta.title` in JSON. |
| `json_level` | `--json_level`, `--json-level` | `5` | Integer `1`–`5` (`1`–`2` summary, `3`–`4` members/signatures, `5` full excerpts/tags/rules/relations). |
| `style` | `--style` | `"auto"` | `"auto"`, `"simple"`, or a handler style name (`"python"`, `"java"`, `"typescript"`, ...). |
| `file` | `--file[=FILE]` | `false` | `false` displays on stdout; `true` writes the format default; non-empty string sets output path. |
| `quiet` | `--quiet` | `false` | Boolean suppressing stderr status messages and stdout file-write summaries. |
| `segment` | `--segment[=MODE]` | `0` | Settings accept maximum directory depth `0`–`5`. The CLI also accepts `file` for one partition per source. |
| `segment_dir` | — | `".tskel"` | Directory (cwd-relative) for partition files when `segment > 0`. |
| `lang` | `--lang` | `null` | Extension selector such as `"py"`, `"js"`, `"php"`, `"tsx"`, or `null` for suffix detection. |
| `public_only` | `--public-only`, `--public_only` | `false` | Filter class methods and constructors to public visibility; keeps constants, functions, tags, and `find_rules`. |
| `globs` | `--glob` (appends) | `[]` | List of non-empty wildcard inclusion strings (`fnmatchcase`). |
| `filters` | `--filter` (appends) | `[]` | List of non-empty Python regex inclusion strings (`re.search`). |
| `excludes` | `--exclude` (appends) | `[]` | List of non-empty Python regex exclusion strings (`re.search`). |
| `disable_gitignore` | `--gitignore[=BOOL]` (inverted) | `false` | `true` (or `--gitignore=0`) disables root and nested `.gitignore` filtering during traversal. |
| `disable_excludes_default` | — | `false` | `true` disables built-in exclusions while keeping configured `excludes`. |
| `comment` | `--comment`, `--comment_scope` | `{enable: true, scope: [all]}` | Documentation comment extraction; see [Source inspection](source-inspection.md#documentation-comments-and-built-in-tags). |
| `comment_tag` | — | `{enable: true, disable_lines: false}` | Built-in `TODO`/`FIXME`/`REVIEW`/`HACK`/`XXX`/`NOTE` tag extraction; see [Source inspection](source-inspection.md#documentation-comments-and-built-in-tags). |
| `find_rules` | — | `[]` | Ordered custom Python regex searches; see [Source inspection](source-inspection.md#custom-regex-searches-find_rules). |
| `relation` | — | `{enable: false, ...}` | Import and class dependency extraction; see [Source inspection](source-inspection.md#relations). |

## Source selection order and glob pitfalls

Patterns match `/`‑normalized paths relative to each input root (without a
leading `./`). Explicit file inputs match against their basename and bypass
`.gitignore`.

| Active inclusion groups | Files accepted (before `.gitignore` check) |
| --- | --- |
| Neither `globs` nor `filters` | Files allowed by built-in and configured `excludes`. |
| `globs` only | Any glob matches **and** `excludes` (built-in + configured) allow the path. |
| `filters` only | Any regex in `filters` matches; both built-in and configured `excludes` are **bypassed**. |
| Both `globs` and `filters` | Any glob matches **and** any regex in `filters` matches; `excludes` are **bypassed**. |

- **Glob syntax (`fnmatchcase`):** Case-sensitive `*`, `?`, `[abc]`, `[!abc]`.
  **`*` matches `/`**, so `*.py` matches both root `repo.py` and nested
  `a/b/repo.py`. **`**` has no special recursive meaning:** `**/*.py` requires a
  `/` and **misses** root-level `.py` files. Brace `{a,b}` and leading `!`
  negation are not supported (`!` is literal).
- **Regex syntax (`re.search`):** Matches anywhere in the relative path unless
  anchored (`^src/`, `\.py$`). Use inline flags such as `(?i)` for
  case-insensitive matching.
- **Gitignore:** Root and nested `.gitignore` rules still apply during directory
  traversal even when `globs` or `filters` match; keep `.gitignore` enabled
  unless ignored files are specifically requested.

## File output and segmentation rules

- **Default output filenames (`file: true` or bare `--file` / `--file=1` / `--file=true`):**
  `.tskel.txt` (`text`), `.tskel.json` (`json`), `.tskel.puml` (`plantuml`),
  and `.tskel.mmd` (`mermaid`).
- **String vs boolean pitfalls:**
  - In YAML, `file: true` selects the format default, while `file: "true"`
    writes to a file literally named `true`. YAML `file: 1` is invalid.
  - On the CLI, `--file=0` and `--file=false` do **not** restore stdout display—they
    write to files literally named `0` and `false`. When a config file enables
    saving, pass a config with `file: false` (or edit it) to capture stdout.
- **Segmentation (`segment` `0`–`5`):**
  - Positive depths write an index at `file` plus directory-grouped partition
    files under `segment_dir` (default `.tskel/`).
  - Passing CLI `--segment` automatically enables default file output when `file`
    is unset (even `--segment=0`); YAML `segment` alone does **not** enable file
    output while `file: false`.
  - `format: json` requires `segment: 0`; combining JSON file output with
    `segment > 0` fails validation. Display mode (`file: false`) always emits a
    single stdout document.
