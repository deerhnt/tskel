# Content filters

[Documentation](../README.md) / [Configuration](configuration.md) / Content filters

## What `--match` does

`--match` keeps only files that contain matching source content. It searches
class names, method names, global function names, comments, and docstrings.
It does not remove declarations from a matching file and does not filter by
filename.

```sh
tskel src --match="Calculator"
```

This command searches each eligible source file. If one file contains a class,
method, global function, comment, or docstring containing `Calculator`, that
whole file is rendered normally. Files with no match are omitted.

Legacy scripts can also pass a complete Python regex with
`--regexp` and `-e`.

## Why use `--match` and `--match-relation`

In medium-to-large repositories, outlining every file produces noisy output and
consumes unnecessary AI context tokens. Conversely, plain text search tools
(`grep`, `rg`) return fragmented lines and false positives from filenames,
imports, or string literals.

| Approach | What you get | Main trade-off |
| --- | --- | --- |
| Full-repo `tskel src` | Every declaration in the project | Too large and noisy when working on one feature |
| Raw `grep` / `rg` | Individual matching lines | No class structure; false positives in strings, imports, and paths |
| `tskel src --match=...` | Whole-file outlines for files with matching symbols or comments | Focused and syntax-aware, but omits callers and dependencies |
| `tskel src --match=... --match-relation` | Matched files plus 1-hop callers, callees, and base classes | Compact architectural neighborhood ready for review, diagrams, or AI context |

Key benefits:

- **Cut noise and save AI context tokens**: Extract only files relevant to a
  target symbol or topic instead of outlining an entire repository.
- **Search syntax, not raw text**: Match parsed class, method, and global
  function names or comments without false positives from filenames, string
  literals, or local variable names.
- **Pull in the right neighborhood automatically**: Add `--match-relation` to
  include 1-hop callers, callees, and base classes without manually chasing
  imports or pulling in transitive 2-hop dependencies.
- **Reuse the same filter across outputs**: Combine `--match` and
  `--match-relation` with text outlines, `--format=mermaid`, `--format=plantuml`,
  `--json`, `--segment=file`, or `tskel-report`.

## Arguments

| Argument | Meaning | Repeating |
| --- | --- | --- |
| `--match=TEXT` | Case-insensitive literal text. A `/PATTERN/[i]` value selects regular-expression mode. | Yes; values use OR |
| `--match-relation[=MODE]` | Expand matched files by 1-hop class relations: `callee`, `caller`, or `all` (comma-separated; bare defaults to `all`). | No (last value wins) |
| `--regexp=REGEX` | Complete Python regular expression. Case-sensitive unless the pattern enables a flag. | Yes; values use OR |
| `-e REGEX` | Short alias for `--regexp`. | Yes; values use OR |

All queries share one filter group. The following command keeps a file
if either the plain text query or the explicit regular expression matches:

```sh
tskel src --match="service" --match="/(handler|worker)/"
```

The options run as a final file-level test after path selection:

1. Inputs, language selection, globs, exclusions, and Gitignore choose the
   eligible files.
2. tskel parses each eligible file once.
3. The content filter searches class names, method names, global function names,
   and parser-recognized comments/docstrings.
4. A matching file goes to the normal renderer. A non-matching file is removed
   before rendering and reporting.

Content filters never change the outline inside a retained file. This is the
main difference from a declaration or line search.

### Syntax examples

```sh
--match="Repo"              # Case-insensitive literal
--match="/Repo/"            # Case-sensitive regular expression
--match="/repo/i"           # Case-insensitive regular expression
--match="/(?i)repo/"         # Regular expression with an inline flag
-m "/Repo|Service/"          # Short alias for --match
```

### Match multiple classes or symbols

Repeat `--match` (or `-m`) to combine multiple targets with OR, or use regex
alternation (`|`) inside `/.../`:

```sh
# Repeat --match (case-insensitive substring OR)
tskel src --match="OrderService" --match="UserService"

# Regex alternation (case-sensitive; add trailing i for case-insensitive)
tskel src --match="/OrderService|UserService/"

# Exact declaration name match with anchors
tskel src --match="/^(OrderService|UserService)$/"

# Combine multiple --match targets with --match-relation
tskel src --match="OrderService" --match="UserService" --match-relation
```

## Search targets

Plain text uses case-insensitive substring matching. The searchable values are:

- class names;
- method names;
- global function names;
- parser-recognized comments and docstrings.

The filter does not search paths, method signatures, executable code, local
function names, or ordinary string literals.

| Source value | Example query | Result |
| --- | --- | --- |
| `class AbcService` | `--match="abcservice"` | Match |
| `def load_item(...)` in a class | `--match="item"` | Match |
| `def greet(...)` at module level | `--match="greet"` | Match |
| Comment `Handles ABC data` | `--match="abc"` | Match |
| Filename `abc_service.py` only | `--match="abc"` | No match |
| String `"abc-service"` only | `--match="abc"` | No match |
| Signature parameter `request_timeout` only | `--match="request"` | No match |

## Regular expressions

Use slash delimiters with `--match`. The trailing `i` flag enables
case-insensitive matching; no other slash-delimited flags are accepted.

```sh
tskel src --match="/abc.test/"
tskel src --match="/abc.test/i"
tskel src --match="/(abc|xyz)/i"
```

Use inline Python flags inside the delimiters, for example
`--match="/(?m)^service/"`. Legacy `--regexp` and `-e` still accept a complete
Python regular expression without slash delimiters.

Repeat `--match` to combine queries. The values are alternatives: a file is
kept when any query matches. Invalid regular expressions fail before files are
processed.

Unsupported trailing slash flags are errors. Invalid Python regular expressions
are rejected before source files are processed. A leading slash without a
closing slash remains a literal text query.

## Expand matched files with `--match-relation`

Add `--match-relation` alongside `--match` (or YAML `filters`/`regexps`) to also
retain files whose classes are directly related to the matched files.

| Form | Retained files | Typical use case |
| --- | --- | --- |
| `--match-relation` (bare) | Matched files + 1-hop `callee` and `caller` files (same as `all`) | Focused refactoring, architecture review, AI context, or class diagram |
| `--match-relation=callee` | Matched files + files defining classes used or inherited by matched files | Dependency review: see what a class relies on |
| `--match-relation=caller` | Matched files + files that use or inherit classes defined in matched files | Impact analysis: see what breaks if a class changes |
| `--match-relation=callee,caller` or `--match-relation=all` | Both directions | Explicit equivalent of bare `--match-relation` |

Relation expansion uses conservative cross-file binding resolution within the
already path-selected files (Python and JavaScript/TypeScript):

### How `--match-relation` works

1. **Path selection runs first**: `--include`, `--exclude`, `.gitignore`, and
   `--lang` determine the candidate file set. `--match-relation` never reads or
   pulls in files outside that boundary.
2. **Single-pass AST analysis**: tskel parses each candidate file once to
   extract declarations, comments, and (when both content filters and
   `--match-relation` are active) internal class relation and inheritance facts.
3. **Seed selection**: `--match` (and YAML `filters` / `regexps`) identifies
   the seed files using OR semantics.
4. **1-hop expansion**: Using `RelationResolver`, tskel expands the seed set by
   one hop along resolved cross-file edges of the 5 supported relation kinds:
   - `create_instance` (instantiating a class, e.g. `OrderRepository()`)
   - `call_instance` (calling a method on an instance of a class)
   - `call_static` (calling a static/class method, e.g. `AuditLogger.record(...)`)
   - `references` (type annotations or symbol references to a class)
   - `inheritance` (extending/inheriting from a base class, e.g. `class OrderService(BaseService)`)
   - For `callee`: if a seed file has an outgoing edge to a target file, retain
     the target file.
   - For `caller`: if another candidate file has an outgoing edge to a seed
     file, retain that caller file.
   - For `all` / `callee,caller` / bare `--match-relation`: retain the union of
     both directions.
5. **Whole-file retention and normal rendering**: Retained files keep their
   original order and are rendered normally as text, JSON, Mermaid, PlantUML,
   segmented files, or HTML reports.

### Important rules and boundaries

- **Depth is strictly 1-hop**: Direct neighbors only. If `A -> B -> C`, matching
  `A` with `--match-relation=callee` retains `A` and `B`, not `C`.
- **Unused imports do not expand**: A file must actually instantiate, call,
  reference, or inherit a resolved class to be linked.
- **Decoupled from `relation.enable`**: `--match-relation` runs internal
  relation extraction only to decide which files to retain. Inline relation
  lines (`new`, `call`, `[References]`) stay off unless `relation.enable: true`
  is also configured.
- **Parse-error resilience**: When `relation.enable` is `false` and relation
  extraction runs only for `--match-relation`, files with Tree-sitter syntax
  errors contribute empty relation facts rather than aborting the run. When
  `relation.enable` is `true`, strict relation error reporting is preserved.
- **Without `--match`**: `--match-relation` is a no-op because every
  path-selected file already matches.
- **Repeating `--match-relation`**: Unlike `--match` (which repeats with OR),
  `--match-relation` stores a single value so the last flag wins. Use
  `--match-relation=callee,caller`, `--match-relation=all`, or bare
  `--match-relation` for both directions.
- **Bare flag placement**: Because bare `--match-relation` accepts an optional
  value (`nargs="?"`), place it after positional paths, or put `--` before
  paths (for example, `tskel --match="OrderService" --match-relation -- src/`).

### Retention breakdown (`examples/match_relation/python/`)

In [examples/match_relation/python/](../../examples/match_relation/python/),
matching `--match="OrderService"` starts from `order_service.py` as the seed:

| File | Role relative to `OrderService` | `--match` only | `callee` | `caller` | bare / `all` |
| --- | --- | --- | --- | --- | --- |
| `order_service.py` | Seed (`class OrderService(BaseService)`) | Retained | Retained | Retained | Retained |
| `base_service.py` | Base class (`inheritance`) | Omitted | Retained | Omitted | Retained |
| `order_repository.py` | Instantiated & typed (`create_instance`, `references`) | Omitted | Retained | Omitted | Retained |
| `audit_logger.py` | Static call (`call_static`) | Omitted | Retained | Omitted | Retained |
| `controller.py` | Uses `OrderService` (`references`, `call_instance`) | Omitted | Omitted | Retained | Retained |
| `db_client.py` | 2-hop (`OrderService -> OrderRepository -> DbClient`) | Omitted | Omitted | Omitted | Omitted |
| `unrelated.py` | No relation to `OrderService` | Omitted | Omitted | Omitted | Omitted |

### Runnable examples

See [examples/match_relation/README.md](../../examples/match_relation/README.md)
for the complete Python and TypeScript sample projects.

```sh
# Callees only (order_service.py + audit_logger.py, base_service.py, order_repository.py)
tskel examples/match_relation/python --match="OrderService" --match-relation=callee

# Callers only (order_service.py + controller.py)
tskel examples/match_relation/python --match="OrderService" --match-relation=caller

# Both directions (bare default = all; db_client.py 2-hop and unrelated.py omitted)
tskel examples/match_relation/python --match="OrderService" --match-relation

# Exclude a specific neighbor while keeping the rest of the 1-hop set
tskel examples/match_relation/python --exclude="audit_logger" --match="OrderService" --match-relation=callee

# TypeScript cross-file ES module resolution
tskel examples/match_relation/typescript --match="OrderService" --match-relation

# Focused Mermaid class diagram for the matched neighborhood
tskel examples/match_relation/python --match="OrderService" --match-relation --format=mermaid --quiet

# Structured JSON or interactive HTML report for only the matched neighborhood
tskel examples/match_relation/python --match="OrderService" --match-relation --json --quiet
tskel examples/match_relation/python --match="OrderService" --match-relation --json | tskel-report
```

Observed stdout for `--match="OrderService" --match-relation=callee --comment=0 --quiet`:

```text
## audit_logger.py

class AuditLogger:
  @staticmethod
  def record(event: str) -> None:


## base_service.py

class BaseService:
  def health_check(self) -> bool:


## order_repository.py

class OrderRepository:
  def __init__(self) -> None:

  def save(self, order_id: str) -> None:


## order_service.py

class OrderService(BaseService):
  def __init__(self, repo: OrderRepository | None = None) -> None:

  def place_order(self, order_id: str) -> None:
```

Observed stdout for `--match="OrderService" --match-relation=caller --comment=0 --quiet`:

```text
## controller.py

class OrderController:
  def __init__(self, service: OrderService) -> None:

  def handle_create(self, order_id: str) -> None:


def run_once(service: OrderService, order_id: str) -> None:

## order_service.py

class OrderService(BaseService):
  def __init__(self, repo: OrderRepository | None = None) -> None:

  def place_order(self, order_id: str) -> None:
```

`db_client.py` (used by `OrderRepository`, 2 hops away) and `unrelated.py` are
excluded automatically in all modes.

## Output behavior

Keep matching files and render their normal output. Content filtering does not
remove individual classes, methods, functions, comments, or relations from a
retained file. Files without a match contribute no document, partition, report
count, class name, or byte total.

`--comment=0` and `--public-only` still control output, but do not restrict
which source values are searched. A hidden standalone comment or module
docstring can therefore retain a file.

```sh
tskel src --include="*.py" --match="/service/i"
```

Here `--include` selects Python paths first. The content filter then retains only
matching Python files. `--exclude`, built-in exclusions, and Gitignore continue
to apply independently.

Presentation options do not change the search:

| Option | Effect on matching | Effect on output |
| --- | --- | --- |
| `--comment=0` | Comments remain searchable | Matched comments are hidden |
| `--public-only` | Private method names remain searchable | Private methods remain hidden |
| `--format=json` | Same source targets are searched | JSON contains only matching files |
| `--segment=file` | Same source targets are searched | Only matching files create partitions |

No result is not an error. It is the normal empty output for the selected
format, with an exit status of 0 for valid input.

## Verified examples

These examples were run against the checked-in `examples` directory on
2026-12-07. Each command uses `--quiet`, so the shown result is stdout only.

### Match a class name

```sh
python -m tskel.cli examples/basic --include="*.py" \
  --match="calculator" --quiet --comment=0
```

Result excerpt:

```text
## sample.py [entry]

def greet(name: str) -> None:

class Base(ABC):
  @abstractmethod
  def calculate(self) -> int:

class Calculator:
  MAX_RETRIES: Final[int]
```

`calculator` matches `Calculator` without case sensitivity. The result keeps
the entire normal `sample.py` outline, including `Base`, `greet`, and unrelated
members of `Calculator`.

### Match a method name

```sh
python -m tskel.cli examples/basic --include="*.py" \
  --match="calculate" --quiet --comment=0
```

Result excerpt:

```text
## sample.py [entry]

class Base(ABC):
  @abstractmethod
  def calculate(self) -> int:
```

The matching method retains its whole file. The output is not reduced to the
matching method.

### Match a global function name

```sh
python -m tskel.cli examples/basic --include="*.py" \
  --match="greet" --quiet --comment=0
```

Result excerpt:

```text
## sample.py [entry]

def greet(name: str) -> None:

class Base(ABC):
  @abstractmethod
  def calculate(self) -> int:
```

`greet` is a module-level function, so it is searchable. As in the class and
method examples, the complete file remains in the result.

### Match comment text

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="store a value" --quiet
```

Observed result:

```text
## repo.py

# Python style example without executing application code.
# Store a value.
class Repo:
  LIMIT: int
```

`store a value` matches the class comment `Store a value.` and retains
`repo.py`.

### Search a hidden comment

```sh
python -m tskel.cli examples/basic --include="*.py" \
  --match="float multiplication" --quiet --comment=0
```

Result excerpt:

```text
## sample.py [entry]

class Calculator:
  def multiply(self, a: int, b: int) -> int:
```

The comment inside `multiply` says `sample: Support float multiplication`.
The comment is searchable even though `--comment=0` hides it from stdout.

### Compare regular-expression case handling

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="/repo/" --quiet --comment=0
```

This command produces no stdout and exits with status 0. The target is `Repo`,
so case-sensitive `/repo/` does not match.

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="/repo/i" --quiet --comment=0
```

Result:

```text
## repo.py

class Repo:
  LIMIT: int
```

The `i` flag makes the same class name match.

### Do not search a filename

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="repo.py" --quiet --comment=0
```

Observed result:

```text
<no stdout>
```

The exit status is 0. `repo.py` is the filename, but it is not source content,
so the file is omitted.

### Do not search an ordinary string

```sh
python -m tskel.cli examples/basic --include="*.py" \
  --match="legacy-service" --quiet --comment=0
```

Observed result:

```text
<no stdout>
```

The exit status is 0. `legacy-service` appears in a Python string assigned to
`legacy_client`; ordinary strings are not searchable.

### Combine multiple queries

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="/(missing|Repo)/" --quiet --comment=0
```

The command retains `repo.py` because the `Repo` alternative matches.

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="/(?i)(missing|repo)/" --quiet --comment=0
```

This produces the same `repo.py` outline. The inline `(?i)` flag controls
case-insensitive matching for the explicit regex.

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="missing" --match="/Repo/i" --quiet --comment=0
```

Observed stdout begins with:

```text
## repo.py

class Repo:
```

Repeated and mixed options are OR alternatives. The `-e` match retains the file
after the plain filter misses.

### Use content filters with JSON

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="repo" --json=compact --quiet --comment=0
```

Result excerpt:

```json
{
  "schema_version": 2,
  "files": [
    {
      "path": "repo.py",
      "language": "py",
      "class_names": ["Repo"]
    }
  ],
  "relations": []
}
```

This is a compacted excerpt of the observed one-line JSON. Only `repo.py` is
present; non-matching files do not appear in the `files` array.

### Observe an invalid regular expression

```sh
python -m tskel.cli examples/styles --include="*.py" \
  --match="/(/" --quiet --comment=0
```

Observed stderr:

```text
tskel: error: argument --match: missing ), unterminated subpattern at position 0
```

The exit status is 2, and no source outline is produced.

## Troubleshooting

### The command returns no output

Check these points in order:

1. Confirm `--include`, `--exclude`, Gitignore, and `--lang` allow the file.
2. Confirm the query appears in a class name, method name, global function name,
   comment, or docstring.
3. Use a plain `--match` for case-insensitive text.
4. Add `i` to slash-delimited regex, for example `/repo/i`.
5. Remember that filenames, local functions, signatures, and ordinary strings
   do not match.

### The output contains unrelated declarations

This is expected. Content filtering works at the file level. A file with one
match is rendered normally.

### A visible declaration does not match

Check whether the text is a declaration name or only part of a signature.
Parameters, return types, decorators, inheritance, and implementation code are
not search targets.

### An expected related file is missing with `--match-relation`

Check these points in order:

1. **Path boundary**: Confirm the file was not filtered out upstream by
   `--include`, `--exclude`, `.gitignore`, or `--lang`.
2. **1-hop limit**: Confirm the file is directly linked to a seed file (1 hop),
   not linked indirectly through an intermediate class (2+ hops).
3. **Direction**: Confirm the mode matches the edge direction (`callee` for
   dependencies of the seed, `caller` for files using the seed, `all` or bare
   `--match-relation` for both).
4. **Actual usage**: Unused imports do not trigger expansion; the file must
   instantiate, call, reference, or inherit a resolved class.
5. **Repeating `--match-relation`**: Passing `--match-relation=callee
   --match-relation=caller` keeps only `caller` (last value wins). Use
   `--match-relation=callee,caller` or `--match-relation=all`.

### Bare `--match-relation` treats a path as an invalid mode

Because bare `--match-relation` uses `nargs="?"`, writing
`tskel --match-relation src/` passes `src/` as the mode value and fails. Place
bare `--match-relation` after paths (`tskel src/ --match="Foo" --match-relation`)
or insert `--` before paths (`tskel --match="Foo" --match-relation -- src/`).

### Inline relation lines do not appear with `--match-relation`

This is expected. `--match-relation` only expands which files are retained. To
display inline relation evidence (`new`, `call`, `[References]`) in the output,
also enable `relation.enable: true` in your YAML configuration.

## Comparison with other selection features

| Feature | Selects by | Unit affected |
| --- | --- | --- |
| `--include` | Relative path wildcard | File (upstream path selection) |
| `--exclude` | Relative path regex | File (upstream path selection) |
| Gitignore | Gitignore path rules | File or directory subtree (upstream path selection) |
| `--match`, `--regexp`, `-e` | Parsed source content (names & comments) | Whole file (seed retention) |
| `--match-relation` | 1-hop cross-file class relations from `--match` seeds | Whole file (adds direct callers/callees) |
| `relation.enable` (YAML) | Inline relation rendering | Lines/edges shown inside retained files |
| `--public-only` | Method visibility | Declaration inside a retained file |
| `--comment=0` | Comment presentation | Comment inside a retained file |

## Configuration

Content filters are available from the CLI, YAML, and Python. YAML uses two
lists:

```yaml
filters:
  - service
  - '/retry/i'
regexps:
  - '(handler|worker)'
match_relation: all
```

`filters` uses the same literal and `/pattern/i` rules as `--match`.
`regexps` contains complete Python regular expressions like `--regexp` and
`-e`. Both keys default to empty lists. `match_relation` accepts a string
(`callee`, `caller`, `all`, or comma-separated) or a list of strings (such as
`[callee, caller]`); CLI `--match-relation` overrides YAML `match_relation`.

CLI values are appended after YAML values. All values use OR semantics:

```yaml
filters:
  - service
```

```sh
tskel src --config=tskel.yaml -e "worker"
```

The effective queries are `service` OR `worker`. Neither CLI option replaces a
YAML list.

Direct Python callers can construct prepared `ContentQuery` values and assign
them to `GeneratorConfig.content_filters` before calling `create_generator()`.
The field stores the same normalized representation used after YAML and CLI
loading.
