# Find Rules: Custom Source Searches

[Documentation](../README.md) / Find Rules: Custom Source Searches

**Find Rules (`find_rules`)** adds named regex search results to tskel's text
outline. Use it to collect audit comments, locate debug calls, or find selected
identifiers across source files. Configure rules in YAML; tskel parses the
sources without executing them.

- [Quick start](#quick-start)
- [Rule settings](#rule-settings)
- [Choose what to search](#choose-what-to-search)
- [Control the displayed result](#control-the-displayed-result)
- [Temporarily disable a rule](#temporarily-disable-a-rule)
- [Matching behavior and limits](#matching-behavior-and-limits)
- [Troubleshooting](#troubleshooting)

## Quick start

Run commands from the **tskel project directory** after following
[Getting Started](../../README.md#installation). These examples use the checkout's
source and configuration files.

Start with the [Python input](../../examples/find_rules/sample.py) and the
[example configuration](../../examples/find_rules/settings.yaml):

```sh
tskel examples/find_rules/sample.py --config=examples/find_rules/settings.yaml --comment=0 --quiet
```

The configuration sets `file: false`, so the command displays its result. It
also disables built-in tags to make the custom results easier to see.
`--comment=0` hides documentation formatting; find rules still search
recognized docstrings.

The input includes a docstring, comments, strings, and a function:

```python
"""@audit: document greeting behavior."""

# @audit: review greeting output.
# SHARED_TOKEN identifies the audit example.
marker = "literal_marker"
shared_token = "SHARED_TOKEN"


def greet(name: str) -> str:
    print(f"Hello, {name}!")
    return f"Hello, {name}!"
```

`--quiet` hides the completion summary so the terminal shows the outline alone.

![Terminal output with Audit Markers on lines 1 and 3, a Debug Calls match on line 10, and two Shared Tokens matches](../assets/find-rules-output.png)

The document on stdout includes:

```text
## sample.py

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

---

def greet(name: str) -> str:
```

`Audit Markers` searches comments, `Debug Calls` searches other source content,
and `Shared Tokens` searches both. Each rule has its own heading. Only rules
with matches produce a section.

## Rule settings

Put an ordered `find_rules` list in your YAML configuration. For example, the
audit rule in the example configuration is:

```yaml
find_rules:
  - id: audit_markers
    title: Audit Markers
    pattern: '@audit:[^\r\n]+'
    target: comment
    enabled: true
```

Use this as part of your normal tskel configuration and select that file with
`--config`. There is no dedicated CLI option for defining rules and no automatic
loading of a separate rule file. See [Configuration](../configuration/configuration.md) for
configuration discovery, precedence, and file selection.

| Field | Required | Default | Meaning |
| --- | --- | --- | --- |
| `id` | Yes | None | Unique rule identifier. |
| `title` | Yes | None | Heading above this rule's matches. |
| `pattern` | Yes | None | Nonempty Python regular expression. |
| `enabled` | No | `true` | `false` retains the definition without executing the rule. |
| `target` | No | `all` | Search `comment`, `non_comment`, or `all` content. |
| `whole_line` | No | `false` | Display the complete physical source line or lines containing a match. |
| `disable_lines` | No | `false` | Omit this rule's `L<number> -` prefixes. |

`id` and `title` must contain nonblank text on one line. All IDs must be unique,
including those of disabled rules. Rules are evaluated and displayed in list
order within each file.

Use single quotes around regex patterns to preserve backslashes. Inline flags
such as `(?i)` provide case-insensitive matching. Unknown fields, invalid targets,
invalid regexes, and incorrect setting types cause configuration errors.

## Choose what to search

| Target | Searches | Example |
| --- | --- | --- |
| `comment` | Recognized language comments and Python module/class/function docstrings. | Both `@audit` lines in the Python input. |
| `non_comment` | Other source content, including code, ordinary strings, and text. | The print call or the `literal_marker` string. |
| `all` | Both categories, with each selected syntax node searched separately. | `SHARED_TOKEN` in a comment and in an ordinary string. |

The default is `all`. A comment marker inside an ordinary string does not make
the string a comment. HTML comments are recognized; classification of embedded
language comments inside HTML is not guaranteed.

`non_comment` is a regex search over source content, not a guarantee that a match
is an actual function call or resolved identifier. A pattern resembling a call
can also match text inside an ordinary string.

Find rules are independent of documentation comments and built-in tags.
`comment.enable`, `comment.scope`, and `comment_tag.enable` do not enable or
disable custom rules. See [Source Inspection](source_inspection.md#comments-and-tags)
for those separate settings.

## Control the displayed result

By default, a result contains the matched text with a one-based starting line
number. The debug rule uses `whole_line: true` to show the surrounding source
line instead of only the matched `print(` or `console.log(` text.

`disable_lines: true` removes line prefixes for one rule. In the example,
`Shared Tokens` consequently displays two plain `SHARED_TOKEN` lines.

To see a multiline match in the JavaScript sample, run:

```sh
tskel examples/find_rules/sample.js --config=examples/find_rules/settings.yaml --comment=0
```

The [JavaScript input](../../examples/find_rules/sample.js) contains:

```javascript
/* @audit: review greeting output.
 * Confirm the greeting before release.
 */
```

The JavaScript output shows the whole-line debug match, the unnumbered token
matches, and the multiline comment together:

**Result:**

```text
### Debug Calls

L9 -     console.log(`Hello, ${name}!`);

---

### Shared Tokens

SHARED_TOKEN
SHARED_TOKEN

---

### Multiline Audit

L1 -
@audit: review greeting output.
 * Confirm the greeting before release.
```

For a multiline match, the starting line prefix occupies its own line. With
`whole_line: true`, every physical source line covered by the match is shown.

## Temporarily disable a rule

Set `enabled: false` to stop a rule without deleting its definition. The
example's `string_markers` rule is disabled even though both sample files contain a
matching string:

```yaml
  - id: string_markers
    title: String Markers
    pattern: literal_marker
    target: non_comment
    enabled: false
```

Change that setting to `enabled: true` and rerun the JavaScript command. Its
output now includes:

```text
### String Markers

L5 - literal_marker
```

Omitting `enabled` also enables a rule. Use YAML booleans without quotes:
`enabled: "false"` and `enabled: 0` are invalid. Disabled rules still undergo
configuration validation, including regex compilation. Disabling execution does
not allow invalid definitions.

The [all-disabled configuration](../../examples/find_rules/all_disabled.yaml)
demonstrates retaining definitions while generating only the outline:

```sh
tskel examples/find_rules/sample.py --config=examples/find_rules/all_disabled.yaml --comment=0
```

It also disables built-in tags. Disabling rules by itself does not disable tags
or structure extraction. Omit `find_rules` or use `find_rules: []` when no custom
rule definitions are needed.

## Matching behavior and limits

- Matching uses selected AST nodes. A pattern may span lines inside one node,
  such as a block comment, but cannot join separate nodes or adjacent comments.
- A rule records the first match for each starting line within one selected
  node. Different nodes on the same line can each produce a result; the results
  are not a count of every regex occurrence.
- `^` and `$` follow Python regex semantics for the selected node's text.
- Text output puts custom-rule sections after built-in comment tags and before
  the source outline. Mermaid and PlantUML output do not render rule sections.
- An enabled `comment` or `non_comment` rule rejects source files with parse
  errors. With only enabled `all` rules, available nodes are searched. Disabled
  rules do not trigger classification errors.
- Patterns are trusted local configuration. Regex execution has no per-match
  timeout.

Python callers can access results through `ExtractionResult.find_results`,
including from an `ExtractionTransform`. See [Python Integration](../python/customize_python.md)
and [Extension Customization](../python/customize_extensions.md).

## Troubleshooting

| Symptom | Check |
| --- | --- |
| No find-rule section appears | Confirm the selected `--config`, the rule's `enabled` value, the target, and whether the pattern matches the selected source files. Empty sections are omitted. |
| A rule does not run after hiding comments | `--comment=0` does not disable rules. Check the pattern and target; docstrings remain searchable as comments. |
| A multiline pattern misses adjacent lines | The lines may belong to separate syntax nodes. Only matches inside one selected node are supported. |
| Fewer matches than expected appear on a line | Each rule records only the first match per starting line of each selected node. |
| A disabled rule still causes a configuration error | Disabled definitions are validated. Correct the invalid field or regex before running. |
| Classification fails | Fix source parse errors or use an `all` rule if comment classification is unnecessary. |
| Diagram output has no rule sections | Find-rule sections are rendered in text output. |

See the [Find Rules example directory](../../examples/find_rules/README.md) for a
file-by-file walkthrough. The broader [sample rule configuration](../../examples/basic/tskel_rules.yaml)
also works with the source files in `examples/basic/`.
