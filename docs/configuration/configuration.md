# Configuration

[Documentation](../README.md) / Configuration

tskel accepts source paths and CLI options, a YAML configuration file, or both.
Run the examples from the `tskel` project directory after following
[Getting Started](../getting_started.md). For complete commands that
combine settings and CLI overrides, see [Configuration workflows](workflows.md).
See the [CLI reference](cli.md) for command-line options by task.

## Select files and settings

Provide one or more files or directories as positional arguments. CLI paths
replace YAML `paths`; if neither is supplied, tskel uses the working directory.
Missing paths cause an error before output is written. Repeated or overlapping
inputs are processed once. Multiple inputs use their common ancestor as the
output base and must share a filesystem root.

Use `--config=FILE` to select YAML explicitly. Otherwise, tskel loads
`tskel.yaml` in the current working directory if it exists. Relative source and
output paths start from the working directory, not the YAML file's directory.
CLI values override YAML; repeatable glob, exclusion, filter, and regexp
patterns are appended after their YAML lists. Unknown YAML keys are errors.

An explicit `--config=settings.json` also accepts a JSON object through the same
YAML loader. JSON files are not automatically discovered. JSON configuration is
separate from JSON output and does not enable parsing JSON source files.

For example, a YAML file can set:

```yaml
paths: [examples/styles]
file: false
format: text
style: auto
public_only: true
comment:
  enable: true
  scope: [class, method]
```

Save it as a file and pass its path with `--config`. Use the path of your own
source directory in `paths` when adapting it to another project.

## Settings reference

Defaults below apply when neither YAML nor the corresponding CLI option sets a
value. A dotted YAML name represents a nested key: `comment.enable` means
`enable` inside `comment`. The checkout's [tskel.yaml](../../tskel.yaml) lists these
application defaults; edit settings there to override them. Use spaces for YAML
indentation, YAML `true`/`false` for booleans,
and lists such as `["src", "tests"]` where a list is required.

| YAML setting | CLI | Default | Example and behavior |
| --- | --- | --- | --- |
| `paths` | positional paths | `["./"]` | `paths: [src, tests]` scans both inputs; CLI paths replace this list. |
| `format` | `--format` | `text` | `format: mermaid` produces Mermaid source. Values: `text`, `plantuml`, `mermaid`, `json`. |
| `title` | YAML/JSON only | omitted | A non-empty string adds a heading to text output and `meta.title` to JSON output. |
| None (CLI only) | `--json`, `--json=compact`, `--json=pretty` | — | Select JSON. Bare `--json` and `--json=compact` use compact output; `--json=pretty` uses two-space indentation. |
| `json_level` | `--detail` | `5` | Integer from 1 to 5. Applies only to JSON output. [Detail levels](../reports/json_format.md#detail-levels) |
| `style` | `--style` | `auto` | `style: simple` uses a language-neutral outline; `python` forces Python layout. See [styles](../reports/output_formats.md#choose-a-format-and-style). |
| `file` | `--output[=FILE]` | `false` | `false` displays; `true` saves to the format default; `file: context.txt` chooses a file. |
| `quiet` | `--quiet` | `false` | `true` hides completion/source messages and write summaries. Generated output, errors, and explicit help remain visible. |
| `segment` | `--segment[=MODE]` | `0` | Settings accept a maximum directory depth from `0` to `5`. The CLI also accepts `file` for one partition per source file. |
| `segment_dir` | YAML only | `.tskel` | `segment_dir: parts` places partition files under `parts/`. Ignored with `segment: 0`. |
| `lang` | `--lang` | `null` | `lang: py` selects the Python handler. `null` uses suffix selection. |
| `public_only` | `--public-only` | `false` | `true` restricts class methods and constructors by visibility. The CLI flag accepts no value. |
| `comment.enable` | `--comment[=BOOL]` | `true` | `false` hides documentation comments. Bare `--comment` enables them. |
| `comment.scope` | `--comment-scope` | `[all]` | `[class, method]` selects class and method documentation. CLI scopes can be repeated or comma-separated. |
| `comment_tag.enable` | YAML only | `true` | `false` hides the built-in comment-tag section. |
| `comment_tag.disable_lines` | YAML only | `false` | `true` retains tags without `L<number> -` prefixes. |
| `globs` | `--include` | `[]` | `globs: ['*.py']` selects wildcard-matching paths. Repeat CLI patterns for OR. |
| `excludes` | `--exclude` | `[]` | `excludes: ['generated/']` excludes matching paths. |
| `filters` | `--match` (appends) | `[]` | Plain or slash-delimited class, method, global function, and comment content queries. |
| `regexps` | `--regexp`, `-e` (append) | `[]` | Complete Python regex content queries. See [content filters](content_filter.md). |
| `match_relation` | `--match-relation[=MODE]` | omitted | Expand `--match` results by 1-hop class relations (`callee`, `caller`, or `all`; bare CLI flag defaults to `all`). CLI overrides YAML. |
| `disable_gitignore` | `--gitignore[=BOOL]` (inverted) | `false` | `true` disables Gitignore filtering; CLI `--gitignore=0` does the same. |
| `disable_excludes_default` | YAML only | `false` | `true` disables built-in exclusions; configured exclusions still apply. |
| `find_rules` | YAML only | `[]` | Add named regex searches. See [Find Rules](../source_inspection/find_rules.md#rule-settings) for all rule fields. |
| `relation` | YAML only | disabled | Enable import and class evidence. See [relation settings](../source_inspection/source_inspection.md#relations). |

Each `find_rules` entry has `enabled: true` by default. Set `enabled: false` to
retain a rule without executing it or displaying its results. All definitions
remain validated when settings load. See the [Find Rules guide](../source_inspection/find_rules.md)
for targets, display options, disabling, and troubleshooting, or run the
[Find Rules examples](../../examples/find_rules/README.md).

`--comment` and `--gitignore` accept case-insensitive boolean values: `true`,
`yes`, `on`, `1`, `t`, or `y` enable them; `false`, `no`, `off`, `0`, `f`, or
`n` disable them. Omit an option to retain YAML. Bare options enable it.
`--output` is different: bare `--output` or `--output=1` chooses
the format default. The value `true` also selects it; other values are filenames.
In particular, `--output=0` selects a file named `0`; the value `false` likewise
selects a file named `false`. Use YAML `file: false` to select display. The CLI
cannot override a YAML `file` filename to display.
In YAML, leave boolean values unquoted: `file: true` selects the default file,
but `file: "true"` selects a file literally named `true`. YAML numbers such as
`file: 1` are invalid.

The CLI accepts `--json` and `--json=compact` for compact JSON, or
`--json=pretty` for indented JSON.

Set `"json_level": 3` in a JSON settings file or `json_level: 3` in YAML
to write declaration details. `--detail=5` overrides that setting for
one run. [Runnable JSON settings](../../examples/output_formats/settings.json).

With `format: json`, `file: true` selects `.tskel.json`. JSON writes require
`segment: 0`; positive depths and `--segment=file` fail before reading sources
or creating files.
See [JSON outlines](../reports/json_format.md)
for the schema and runnable examples.

For a split text outline, use `tskel examples --segment=1`.
The corresponding settings are `format: text`, `file: true`, and `segment: 1`.
`file` selects saving and `segment` sets the maximum directory depth. An explicit CLI
`--segment` enables default file output when needed. YAML `segment` takes
effect when file output is enabled. Use `tskel examples --segment=file` for a
separate output per source, such as `.tskel/basic/sample.py.txt`.

This filters the [style examples](../../examples/styles/README.md) to Python:

```sh
tskel --config=examples/styles/settings.yaml --include='*.py'
```

The stderr status reports one source file and the stdout document has `## repo.py`.

This also selects only `repo.py`. See [Output Formats](../reports/output_formats.md#split-a-large-result)
for a complete segmentation configuration and resulting file paths.

For either selection command above, stdout begins with the selected file and
its outline (excerpt):

```text
## repo.py

# Python style example without executing application code.
# Store a value.
class Repo:
  LIMIT: int
```

This example uses [the style sample settings](../../examples/styles/settings.yaml)
and selects Python public methods:

```sh
tskel --config=examples/styles/settings.yaml --lang=py --public-only
```

The displayed result contains `repo.py` and `class Repo`; the Java sample is
not selected. `--public-only` filters class methods and constructors according
to language visibility. It does not remove top-level functions, constants, tags,
or custom search results.

For a visible public-member comparison, run:

```sh
tskel examples/basic/sample.java --public-only
```

Stdout contains the public constructor and method, while the private
`retryCount` field is absent (constants remain included):

```text
## sample.java

// Sample Java class for tree-sitter parsing.
// @audit: job queued successfully
// @audit: retry attempt
// after timeout
class RetryPolicy
  static final int MAX_RETRIES

  static final String legacy_client

  public RetryPolicy(Repository repo, Logger logger)

  public void run()
```

## Glob and regex selection

Use quoted `--include` patterns for wildcard inclusion. They match the complete
relative path, case sensitively, using Python `fnmatchcase()` syntax: `*`, `?`,
`[abc]`, and `[!abc]`. Paths use `/` on all platforms. Use patterns without a
leading `./` or absolute root.

**`*` matches `/` too.** `*.py` therefore selects Python files at the input root
and in nested directories. `src/*.py` includes deeper files under `src/`.
`**` has no special recursive meaning: `**/*.py` requires a `/`, so it does not
select a root-level `repo.py`. There is no brace expansion or leading `!`
exclusion rule; a leading `!` is literal.

```sh
tskel examples/styles --include='*.py'
tskel . --include='src/*.py' --include='src/*.js'
```

For the first command, the displayed outline starts with `## repo.py` and
contains `class Repo`; `repo.java` is excluded. The second command selects
only matching Python or JavaScript paths under `src/`.

| Selection settings | Accepted files before Gitignore |
| --- | --- |
| No glob | Files allowed by default and configured exclusions. |
| Globs | Any glob matches, and exclusions allow the file. |

Glob rejection happens before the file's exclusion and Gitignore checks. Directories
are not rejected for failing a filename glob; current exclusion/Gitignore pruning
still applies. Glob selection cannot override Gitignore. Explicit file
inputs retain their existing Gitignore bypass and match against their basename.

YAML `globs: ['*.py', '*.js']` supplies the same patterns. CLI `--include` values
append to that list, as exclusions do. Empty lists impose no glob restriction.
Nulls, scalar YAML values, non-string items, and empty strings are errors.
See the [runnable style examples](../../examples/styles/README.md#select-source-paths).

## Languages

tskel has 19 handlers covering these 18 language groups and default suffixes:

| Language | Suffixes | Language | Suffixes |
| --- | --- | --- | --- |
| C | `.c`, `.h` | C++ | `.cpp`, `.hpp` |
| C# | `.cs` | CSS | `.css` |
| Elixir | `.ex` | Go | `.go` |
| HTML | `.html`, `.htm`, `.xhtml` | Java | `.java` |
| JavaScript | `.js`, `.jsx` | Kotlin | `.kt`, `.kts` |
| Lua | `.lua` | PHP | `.php` |
| Python | `.py`, `.py3` | Ruby | `.rb` |
| Rust | `.rs` | Scala | `.scala` |
| Swift | `.swift` | TypeScript | `.ts`, `.tsx` |

TypeScript and TSX have separate handlers. `--lang` accepts extension-style
selectors such as `py`, `cpp`, and `tsx`. CLI selection takes priority over YAML
`lang`, then the file suffix determines the handler. By default `.h` uses C.
An explicit language does not add arbitrary suffixes to directory discovery or
bypass filters. An unknown selector activates no parser. JSON and SCSS are not
supported inputs. HTML and CSS have no native class declarations, although
their recognized comments and custom searches can still be useful.

## Filter paths and comments

Directory traversal honors root and nested `.gitignore` files by default. Use
`--gitignore=0` to disable Gitignore filtering. Explicit file inputs do
not use Gitignore rules. Built-in exclusions apply unless YAML sets
`disable_excludes_default: true`.

`--exclude` accepts repeatable Python regular expressions matched against paths
relative to each input root, using `/`. Gitignore still applies independently.
A single file uses its parent as the matching root.

YAML `filters` and `regexps`, plus repeatable `--match`, `--regexp`, and `-e`
values, run after path selection and keep files with matching class, method,
global function, or comment text. YAML values run first conceptually; CLI values
are appended, and all values combine with OR.

Add YAML `match_relation` (or CLI `--match-relation[=MODE]`) alongside content
filters to also retain 1-hop related class files (`callee`, `caller`, or `all`):

```yaml
filters:
  - OrderService
match_relation: callee # or: caller, all, "callee,caller", or [callee, caller]
```

`--match-relation` runs within the already path-selected files (so `--include`,
`--exclude`, and `.gitignore` still apply), overrides YAML `match_relation` when
passed on the CLI, and does not enable inline relation output unless
`relation.enable: true` is also set. See [Content filters](content_filter.md).

Documentation comments are enabled by default. `--comment=0` disables
them; `--comment=1` enables them. Use `--comment-scope=global,class` or
repeat `--comment-scope` to select `global`, `class`, `method`, or `all`.
Comment tags and custom search results have separate settings; see
[Source Inspection](../source_inspection/source_inspection.md).

For example, if `src/.gitignore` contains `generated/`, scanning `src` normally
omits `src/generated/model.py` from the outline. `tskel src --gitignore=0`
allows that file to appear unless another exclusion rejects it. Explicit file
inputs bypass Gitignore regardless of this option.

For a complete runnable configuration, see
[examples/basic/tskel.yaml](../../examples/basic/tskel.yaml). Relation options are documented in
[Source Inspection](../source_inspection/source_inspection.md#relations).
