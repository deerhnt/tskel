# Source Inspection, Find Rules, and Relations

`tskel` provides four independent source-inspection mechanisms in YAML or JSON
configuration: **documentation comments** (`comment`), **built-in tags**
(`comment_tag`), **custom regex searches** (`find_rules`), and **relations**
(`relation`). Comment markers (such as `@audit:`) are plain searchable text, not
executable annotation directives.

## Documentation comments and built-in tags

```yaml
comment:
  enable: true
  scope: [global, class, method]

comment_tag:
  enable: true
  disable_lines: false
```

- **`comment`:** Controls declaration documentation in outlines (`enable`
  defaults to `true`, `scope` defaults to `[all]`). Valid `scope` items are
  `global` (file/module and top-level functions), `class` (classes and class
  constants), `method` (methods and constructors), and `all` (YAML requires a
  list, not comma-separated strings; CLI `--comment_scope` accepts repeated flags
  or comma-separated values). Python module, class, and function docstrings can
  supply comment text. `--comment=0` disables only this section.
- **`comment_tag`:** YAML/JSON-only setting extracting `TODO`, `FIXME`,
  `REVIEW`, `HACK`, `XXX`, and `NOTE` from comments (`enable: true` by default).
  `disable_lines: true` omits `L<line> - ` prefixes in text output (JSON level 5
  `comment_tags` retains line numbers). Independent of `comment.enable` and
  `find_rules`.

## Custom regex searches (`find_rules`)

`find_rules` runs ordered Python `re` regular-expression searches across parsed
source files (YAML/JSON configuration only; there is no CLI flag or separate
auto-loaded rule file). `tskel` does **not** run `ast-grep` structural YAML
rules inside `find_rules`.

| Field | Required | Default | Meaning |
| --- | --- | --- | --- |
| `id` | Yes | — | Unique, non-blank single-line rule identifier (validated even when `enabled: false`). |
| `title` | Yes | — | Non-blank single-line heading rendered above matches in text outlines. |
| `pattern` | Yes | — | Non-empty Python regular expression (`(?i)`, `(?m)`, `(?s)` inline flags supported). |
| `target` | No | `"all"` | `"comment"` (comments and Python docstrings), `"non_comment"` (code and ordinary strings), or `"all"`. |
| `enabled` | No | `true` | Boolean; `false` keeps and validates the rule without executing it. |
| `whole_line` | No | `false` | Boolean; `true` renders full physical line(s) containing each match instead of the matched span alone. |
| `disable_lines` | No | `false` | Boolean; `true` omits `L<line> - ` prefixes in text output (JSON level 5 `find_results` keeps line numbers). |

Equivalent YAML and JSON `find_rules` settings (double backslashes in JSON):

```yaml
file: false
comment_tag:
  enable: false
find_rules:
  - id: audit_markers
    title: Audit Markers
    pattern: '@audit:[^\r\n]+'
    target: comment
```

```json
{
  "file": false,
  "comment_tag": {"enable": false},
  "find_rules": [{
    "id": "audit_markers",
    "title": "Audit Markers",
    "pattern": "@audit:[^\\r\\n]+",
    "target": "comment"
  }]
}
```

Run from the `tskel` project directory:

```sh
tskel examples/find_rules/sample.py --config=audit.yaml --comment=0
```

Expected stdout includes `### Audit Markers` with `L1 - @audit: document greeting behavior.`
and `L3 - @audit: review greeting output.` (`--comment=0` does not disable
`find_rules`). Rules with zero matches omit their section.

### `find_rules` matching boundaries

- Searches run **per syntax node**; a regex cannot span across separate AST
  comment/code nodes.
- Within one searched node, **only the first match starting on each physical
  line** is retained.
- `target: non_comment` searches ordinary string literals as well as code, so a
  call-shaped regex can match inside a string; comment markers inside ordinary
  strings are `non_comment`, not `comment`.
- Accurate `comment` vs `non_comment` classification requires parseable source
  (embedded script/style comments inside HTML are not guaranteed to classify
  separately).
- Always test both a matching and a nonmatching input when adding or editing a
  rule.

## Relations

`relation` extracts import and class-level dependency evidence across selected
source files (YAML/JSON only; no CLI flag):

```yaml
relation:
  enable: true
  include_import: true
  class:
    create_instance: true
    call_instance: false
    call_static: false
    references: true
```

- `relation.enable` defaults to `false` (all nested keys are still type-checked
  when `enable: false`).
- When `relation.enable: true`, `include_import`, `class.create_instance`, and
  `class.references` default to `true`, while `class.call_instance` and
  `class.call_static` default to `false`.
- Relations are resolved only from the **selected** source files without
  unknown-target placeholders; narrowing `paths`/`globs`/`filters` can omit
  cross-file links whose target file was excluded.
- In JSON output, `relations` (and `exports`, which does not require
  `relation.enable`) appear only at `json_level: 5`.
