# Find Rules Examples

Use find rules to add named regex search results to a source outline. These
examples cover comments, code, strings, multiline matches, and temporarily
disabled rules. Source files are parsed, not executed.

Run commands from the tskel project directory after following
[Getting Started](../../docs/getting_started.md).

For the complete settings reference, search semantics, and troubleshooting,
read the [Find Rules guide](../../docs/source_inspection/find_rules.md). This README explains the
files in this directory and the output each example produces.

## Files and rules

| File | Purpose |
| --- | --- |
| [sample.py](sample.py) | Python module docstring, comments, ordinary strings, and a print call. |
| [sample.js](sample.js) | JavaScript block/line comments, ordinary strings, and a console call. |
| [settings.yaml](settings.yaml) | Four enabled rules and one disabled rule. |
| [all_disabled.yaml](all_disabled.yaml) | Retained rule definitions with execution disabled. |

| Rule | Setting to notice | Result |
| --- | --- | --- |
| `audit_markers` | `target: comment`, `enabled: true` | Python docstring and comments in both files. |
| `debug_calls` | `target: non_comment`, `whole_line: true` | Complete print/console source lines. Omitting `enabled` keeps the rule enabled. |
| `shared_tokens` | `target: all`, `disable_lines: true` | `SHARED_TOKEN` from comments and ordinary strings, without line prefixes. |
| `multiline_audit` | Pattern includes a newline | Both audit lines from one JavaScript block-comment node. |
| `string_markers` | `enabled: false` | No results or section, although both files contain `literal_marker`. |

## Search Python and JavaScript

```sh
tskel examples/find_rules/sample.py examples/find_rules/sample.js --config examples/find_rules/settings.yaml --comment 0
```

The command emits a summary for two source files on stderr and an outline with
search sections on stdout. `file: false` makes output independent of the checkout's default
configuration. Built-in tags are disabled in this example configuration.
`--comment 0` hides documentation formatting; rules still search docstrings.

The Python file contains these sections:

```text
### Audit Markers

L1 - @audit: document greeting behavior.
L3 - @audit: review greeting output.

---

### Debug Calls

L10 -     print(f"Hello, {name}!")

---

### Shared Tokens

SHARED_TOKEN
SHARED_TOKEN
```

The JavaScript file also shows a multiline result. Its line number appears on
its own line because the match spans two source lines:

```text
### Multiline Audit

L1 -
@audit: review greeting output.
 * Confirm the greeting before release.
```

Patterns search selected AST nodes separately. A multiline pattern can span
lines in one block comment, but cannot join adjacent comment nodes. Repeated
matches on the same starting line of one node produce only the first result;
different nodes on that line can each produce a result.

## Temporarily enable a retained rule

In `settings.yaml`, change the `string_markers` rule to:

```yaml
  - id: string_markers
    title: String Markers
    pattern: literal_marker
    target: non_comment
    enabled: true
```

Run the same command again. Both files now include:

```text
### String Markers

L5 - literal_marker
```

Set `enabled: false` to hide that rule again without deleting its definition.
The default is `true`. Leave YAML booleans unquoted: `enabled: "false"` is a
configuration error. Disabled definitions still require valid IDs, titles,
patterns, and other fields; duplicate IDs and invalid regexes remain errors.

## Disable every rule

```sh
tskel examples/find_rules/sample.py --config examples/find_rules/all_disabled.yaml --comment 0
```

The result contains the Python outline without find-rule sections:

```text
## sample.py

def greet(name: str) -> str:
```

Rule disabling does not disable structure extraction or built-in comment tags.
The example separately disables tags with `comment_tag.enable: false`.

Find-rule sections are rendered in text output. Mermaid and PlantUML output
remain diagram source without these sections. For field details and limitations,
see [Find Rules](../../docs/source_inspection/find_rules.md#matching-behavior-and-limits).
