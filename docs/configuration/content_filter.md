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

## Arguments

| Argument | Meaning | Repeating |
| --- | --- | --- |
| `--match=TEXT` | Case-insensitive literal text. A `/PATTERN/[i]` value selects regular-expression mode. | Yes; values use OR |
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

## Comparison with other selection features

| Feature | Selects by | Unit removed from output |
| --- | --- | --- |
| `--include` | Relative path wildcard | File |
| `--exclude` | Relative path regex | File |
| Gitignore | Gitignore path rules | File or directory subtree |
| `--match`, `--regexp`, `-e` | Parsed source content | Whole file |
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
```

`filters` uses the same literal and `/pattern/i` rules as `--match`.
`regexps` contains complete Python regular expressions like `--regexp` and
`-e`. Both keys default to empty lists.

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
