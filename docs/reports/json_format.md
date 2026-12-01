# JSON output format

[Documentation](../README.md) / [Reports and output formats](README.md) / JSON output format

tskel emits a UTF-8 JSON document describing selected source files. Use it
with `tskel-report` to create an interactive HTML report with filters for
declarations and available source evidence.

```sh
tskel examples/styles/repo.py --json | tskel-report
```

This writes `report.html` in the working directory. See [HTML reports](html_reports.md)
for navigation and output options.

The JSON document uses schema version 2. Generate it from the project root:

```sh
tskel examples/styles/repo.py --json
tskel examples/styles/repo.py --json --json_level=3 --file=outline.json
tskel examples/styles/repo.py --json | python -m json.tool
```

`--json` and `--json=compact` produce compact JSON. `--json=pretty` and
`--format=json` use two-space indentation. Layout changes whitespace only.
When multiple format options are present, the last one wins.

In display mode stdout contains the JSON and stderr contains status messages.
Use bare `--file` to save to `.tskel.json`, or `--file=FILE` to choose a path.
In file mode stdout contains a write summary. `--quiet` suppresses status and
write summaries. JSON cannot be saved as segmented output. For shared CLI
behavior, see [Output streams and exit status](output_formats.md#output-streams-and-exit-status).

An explicit YAML or JSON settings file can select the format and detail level.
CLI values override the corresponding settings. A non-empty `title` adds
`meta.title` at every detail level.

```json
{
  "paths": ["examples/styles/repo.py"],
  "format": "json",
  "json_level": 3,
  "title": "Source overview"
}
```

See the [runnable JSON settings](../../examples/output_formats/settings.json)
and [configuration guide](../configuration/configuration.md) for input selection and other
settings.

## Detail levels

Set `--json_level=N`, `--json-level=N`, or `json_level` in settings to an
integer from 1 to 5. The default is 5.

| Level | Included fields |
| --- | --- |
| 1–2 | Document and file metadata plus each top-level declaration's `kind`, `name`, and `qualified_name`. |
| 3–4 | Adds members, visibility, modifiers, inheritance, and signatures, including parameter types and defaults. |
| 5 | Adds source excerpts, spans, comments, tags, exports, find-rule results, and relations. |

Omitted fields belong to a higher tier. Within a tier, empty collections use
`[]` and unavailable scalar values use `null` where the field is nullable.

## Document and file objects

| Field | Level | Meaning |
| --- | --- | --- |
| `schema_version` | All | Integer `2`. |
| `files` | All | Array of selected source files in selection order. |
| `meta` | All, when configured | Object containing the string `title`. |
| `relations` | 5 | Array of relation events across selected files. |

For an empty selection without a configured title, level 5 produces
`{"schema_version":2,"files":[],"relations":[]}`. Lower levels omit `relations`.

Each file is an object with these fields:

| Field | Level | Meaning |
| --- | --- | --- |
| `path` | All | Source path relative to the input base, using `/` for directory separators. |
| `language` | All | Handler identifier, such as `py` or `ts`, or `null` if unavailable. |
| `is_entry` | All | Boolean indicating whether the handler detected an entry point. |
| `class_names` | All | Array of detected class names. Use `declarations` for other kinds. |
| `declarations` | All | Array of containers, file-level callables, and attributes in source order. |
| `comments` | 5 | Array of file documentation strings. |
| `comment_tags` | 5 | Objects containing `tag`, `text`, and one-based `line`. |
| `find_results` | 5 | Objects containing the rule `id`, `title`, and a `matches` array of `line` and `text` objects. Sections with no matches are omitted. |
| `exports` | 5 | Export records with `name`, nullable `binding` and `module`, and source `line` and `start_byte`. |

The [input path rules](../configuration/configuration.md#select-files-and-settings) describe
how the base is chosen. Tags and find matches retain line numbers even when
text output hides them. Exports can appear even with relation analysis disabled.

## Declarations and members

Every declaration carries a `kind`, `name`, and `qualified_name`. A qualified
name describes its scope, such as `Repo.label`. Nested containers are listed
in `declarations` with their qualified names. Members of a container are
listed under `members` in source order. Supported kinds depend on the language
handler.

At levels 3–5, declarations include nullable `visibility` and a `modifiers`
array. Additional fields depend on the declaration:

| Declaration | Fields |
| --- | --- |
| Container | `bases`, `interfaces`, and `members` arrays plus the boolean `is_abstract`. `bases` is the combined parent list, while `interfaces` identifies explicitly implemented interfaces when the handler distinguishes them. |
| Callable | `parameters` array plus nullable `return_type` and `declaration_keyword`. Methods, constructors, functions, and callable properties use these fields. |
| Attribute or constant | Nullable `type`. Non-callable properties also use this field. |

Parameter objects contain nullable `name`, `type`, and `default` strings plus
the boolean `is_receiver`. Level 5 adds nullable `source` with the parameter's
original spelling. Types and defaults are source text where supported. For
example, a default of `3` is emitted as `"3"`.

Level 5 adds `comments`, nullable `source`, nullable `span`, and nullable
`line` to declarations. `line` is the one-based start of the declaration.
`source` contains a declaration header or field declaration, including any
line breaks within that excerpt. Callable and container bodies are excluded.
The span covers the declaration, with zero-based inclusive `start_byte` and
exclusive `end_byte` offsets. Source line numbers are one-based. Comments
follow the configured scopes. Declaration coverage depends on the handler.
Local declarations inside function bodies are outside this schema. `--style`
does not change the structured data.

## Relation events

Each event has a `kind`, `source` and `target` endpoint objects, a nullable
`line`, a `start_byte`, and a nullable `expression` containing available source
evidence. Each endpoint has `path`, `qualified_name`, and `start_byte` fields.
Unavailable endpoint details are `null`.

Resolved inheritance within the selected files is included even when relation
analysis is disabled. Unresolved base types remain in `bases`. Other events
follow the configured relation kinds, including `create_instance`,
`call_instance`, `call_static`, and `references`. Unresolved events have a
null target path and may carry a `target_name` on the event itself. Import
events follow `relation.include_import` and include `module`, `target_name`,
and `binding` fields. Imports can refer to modules outside the selected files.
See [Source inspection](../source_inspection/source_inspection.md#relations) for relation settings.

## Examples and consumers

Use [tskel-report](html_reports.md) to browse the JSON as an HTML report.

For a small example, run `tskel examples/styles/repo.py --json --json_level=1`.
The document below has been expanded across lines for readability:

```json
{
  "schema_version": 2,
  "files": [
    {
      "path": "repo.py",
      "language": "py",
      "is_entry": false,
      "class_names": ["Repo"],
      "declarations": [{"kind": "class", "name": "Repo", "qualified_name": "Repo"}]
    }
  ]
}
```

- Generate the [complete level 5 example](../../examples/output_formats/repo.json)
  with `tskel --config=examples/output_formats/json.yaml`.
- See [Python integration](../python/customize_python.md#consume-structured-json)
  for reading the generated document in Python.

Compare the level 1 result with the titled level 3 example:

```sh
tskel --config=examples/output_formats/settings.json --quiet
```

`meta.title` is `Source overview`. The `Repo` declaration now has a `members`
array; its `label` entry shows the parameter type, return type, and static modifier:

**Result:**

```json
{
  "kind": "method",
  "name": "label",
  "qualified_name": "Repo.label",
  "visibility": "public",
  "modifiers": ["static"],
  "return_type": "str",
  "declaration_keyword": null,
  "parameters": [
    {
      "name": "value",
      "type": "int",
      "default": null,
      "is_receiver": false
    }
  ]
}
```
