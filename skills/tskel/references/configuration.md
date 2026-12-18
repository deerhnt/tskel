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
  values. CLI `--include`, `--exclude`, `--match`, and `--regexp`/`-e` **append**
  to configured lists in YAML-then-CLI order.
- **JSON boundaries:** JSON configuration is distinct from `format: json`
  output and does **not** add a JSON source-file parser.

Minimal YAML configuration (JSON uses the same keys and types):

```yaml
paths: [examples/styles]
globs: ['*.py']
file: false
format: json
json_level: 3
```

Successful config parsing alone does not prove filters match intended files—always
verify with a real run (`tskel --config=settings.yaml`).

## Settings reference

Omit keys that can stay at their defaults. Use real YAML/JSON booleans and
integers (`true`, `false`, `null`, `0`–`5`), never quoted strings for booleans.

| Setting | CLI override | Default | Accepted values and behavior |
| --- | --- | --- | --- |
| `paths` | `paths ...` | `["./"]` | Non-empty list of non-blank files or directories; CLI paths replace this list. |
| `format` | `--format`, `--json[=compact\|pretty]` | `"text"` | `"text"`, `"json"`, `"plantuml"`, or `"mermaid"`. |
| `title` | — | omitted | Non-empty string adding a text report heading and `meta.title` in JSON. |
| `json_level` | `--detail` | `5` | Integer `1`–`5` (`1`–`2` summary, `3`–`4` members/signatures, `5` full excerpts/tags/rules/relations). |
| `style` | `--style` | `"auto"` | `"auto"`, `"simple"`, or a handler style name (`"python"`, `"java"`, `"typescript"`, ...). |
| `file` | `--output[=FILE]` | `false` | `false` displays on stdout; `true` writes the format default; non-empty string sets output path. |
| `segment` | `--segment[=MODE]` | `0` | Settings accept maximum directory depth `0`–`5`. The CLI also accepts `file` for one partition per source. |
| `segment_dir` | — | `".tskel"` | Directory (cwd-relative) for partition files when `segment > 0`. |
| `lang` | `--lang` | `null` | Extension selector such as `"py"`, `"js"`, `"php"`, `"tsx"`, or `null` for suffix detection. |
| `public_only` | `--public-only` | `false` | Filter class methods and constructors to public visibility; keeps constants, functions, tags, and `find_rules`. |
| `globs` | `--include` (appends) | `[]` | List of non-empty wildcard inclusion strings (`fnmatchcase`). |
| `excludes` | `--exclude` (appends) | `[]` | List of non-empty Python regex exclusion strings (`re.search`). |
| `filters` | `--match` (appends) | `[]` | Plain or `/REGEX/[i]` OR alternatives over class, method, global function, and comment/docstring text. |
| `regexps` | `--regexp`, `-e` (append) | `[]` | Complete Python regex OR alternatives over the same content targets. |
| `match_relation` | `--match-relation[=MODE]` | omitted | Expand `--match`/`filters`/`regexps` seeds by 1-hop class relations: string (`"callee"`, `"caller"`, `"all"`, `"callee,caller"`) or string list (`[callee, caller]`). CLI overrides YAML; bare `--match-relation` defaults to `all`. |
| `disable_gitignore` | `--gitignore[=BOOL]` (inverted) | `false` | `true` (or `--gitignore=0`) disables root and nested `.gitignore` filtering during traversal. |
| `disable_excludes_default` | — | `false` | `true` disables built-in exclusions while keeping configured `excludes`. |
| `comment` | `--comment`, `--comment-scope` | `{enable: true, scope: [all]}` | Documentation comment extraction; see [Source inspection](source-inspection.md#documentation-comments-and-built-in-tags). |
| `comment_tag` | — | `{enable: true, disable_lines: false}` | Built-in `TODO`/`FIXME`/`REVIEW`/`HACK`/`XXX`/`NOTE` tag extraction; see [Source inspection](source-inspection.md#documentation-comments-and-built-in-tags). |
| `find_rules` | — | `[]` | Ordered custom Python regex searches; see [Source inspection](source-inspection.md#custom-regex-searches-find_rules). |
| `relation` | — | `{enable: false, ...}` | Import and class dependency extraction; see [Source inspection](source-inspection.md#relations). |

## Source selection order and glob pitfalls

Patterns match `/`‑normalized paths relative to each input root (without a
leading `./`). Explicit file inputs match against their basename and bypass
`.gitignore`.

| Active globs | Files accepted (before `.gitignore` check) |
| --- | --- |
| None | Files allowed by built-in and configured `excludes`. |
| Configured or CLI globs | Any glob matches **and** `excludes` (built-in + configured) allow the path. |

- **Glob syntax (`fnmatchcase`):** Case-sensitive `*`, `?`, `[abc]`, `[!abc]`.
  **`*` matches `/`**, so `*.py` matches both root `repo.py` and nested
  `a/b/repo.py`. **`**` has no special recursive meaning:** `**/*.py` requires a
  `/` and **misses** root-level `.py` files. Brace `{a,b}` and leading `!`
  negation are not supported (`!` is literal).
- **Regex syntax (`re.search`):** Matches anywhere in the relative path unless
  anchored (`^src/`, `\.py$`). Use inline flags such as `(?i)` for
  case-insensitive matching.
- **Gitignore:** Root and nested `.gitignore` rules still apply during directory
  traversal even when `globs` match; keep `.gitignore` enabled
  unless ignored files are specifically requested.
- **Content filters & `--match-relation`:**
  - `filters`/`regexps` (`--match`, `--regexp`, `-e`) run **after** path
    selection and retain whole files using OR semantics. They search class,
    method, global function names, and comments/docstrings (not filenames,
    ordinary strings, or method signatures). Repeat `--match` or use
    `/ClassA|ClassB/` to target multiple classes.
  - `match_relation` (`--match-relation[=MODE]`) expands matched seed files by
    1 hop across resolved `create_instance`, `call_instance`, `call_static`,
    `references`, and `inheritance` edges within the already path-selected
    files (Python and JS/TS). Unused imports and 2-hop dependencies are
    excluded; without content filters it is a no-op.
  - Unlike `--match`, CLI `--match-relation` is single-valued (last flag wins)
    and overrides YAML `match_relation`. Place bare `--match-relation` after
    positional paths or insert `--` before paths (`tskel --match="Foo" --match-relation -- src/`).

## File output and segmentation rules

- **Default output filenames (`file: true` or bare `--output` / `--output=1` / `--output=true`):**
  `.tskel.txt` (`text`), `.tskel.json` (`json`), `.tskel.puml` (`plantuml`),
  and `.tskel.mmd` (`mermaid`).
- **String vs boolean pitfalls:**
  - In YAML, `file: true` selects the format default, while `file: "true"`
    writes to a file literally named `true`. YAML `file: 1` is invalid.
  - On the CLI, `--output=0` and `--output=false` do **not** restore stdout display—they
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
