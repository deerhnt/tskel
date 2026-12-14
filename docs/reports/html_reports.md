# HTML reports

[Documentation](../README.md) / [Reports and output formats](README.md) / HTML reports

`tskel-report` turns [tskel JSON output](json_format.md) into a single HTML file.
It ships with tskel and supports all JSON detail levels. Conversion uses the
data in the JSON and requires no access to the original source files.

## Generate a report

Run these examples from the project root. Pipe JSON directly into the converter
to write `report.html` in the working directory:

```sh
tskel examples/styles/repo.py --json | tskel-report
```

Save the JSON first when you want to keep it for later use:

```sh
tskel --json --config=examples/output_formats/settings.json --output=outline.json
tskel-report outline.json
```

Omit the input path or pass `-` to read stdin. Use `-o FILE` or
`--output=FILE` to choose a different path, or `--output=-` for stdout.
An existing output file is overwritten. `python -m tskel_report` accepts the
same arguments.
If the JSON has `meta.title`, the report title is `tskel report: <title>`.
Use `--title="My project"` to supply a title for the page and browser tab.

### Include search results or relations

```sh
tskel examples/find_rules/sample.py --config=examples/find_rules/settings.yaml --json | tskel-report --output=find-report.html
tskel --config=examples/relations/settings.yaml --json | tskel-report --output=relations-report.html
```

The first report includes the **Find results** tab with matches such as
**Audit Markers**. The second includes **Relations** using the sample's enabled
relation settings. The converter displays evidence from the supplied JSON.
These examples use the default JSON detail level of 5. Choose the detail level
and evidence settings when generating the input.

**Result:**

| Report | Tab | Example evidence |
| --- | --- | --- |
| `find-report.html` | Find results | `Audit Markers` in `sample.py`: line 1 contains `@audit: document greeting behavior.` and line 3 contains `@audit: review greeting output.` |
| `find-report.html` | Find results | `Debug Calls` in `sample.py`: line 10 shows `print(f"Hello, {name}!")`. |
| `relations-report.html` | Relations | `Client` constructs `Cache` and calls `MathUtil.round`. |

Open **Find results** in `find-report.html` to see the matches and their source lines.

![Find results tab showing audit markers, a debug call, and shared token matches](../assets/tskel-html-find-results.png)

Open **Relations** in `relations-report.html` and select `client.js` in the
file tree to focus on that file's imports, references, and calls.

![Relations tab filtered to client.js, showing the Repo import and Cache construction](../assets/tskel-html-relations.png)

| JSON detail | What the report can show |
| --- | --- |
| 1–2 | File metadata and top-level declaration names and kinds. |
| 3–4 | Member declarations, visibility, modifiers, signatures, and inheritance. |
| 5 | Available source excerpts, comments, tags, find results, exports, and relations. |

## Review the report

Open `report.html` in a browser. The report always has a Declarations tab.
Find results, Tags, Exports, and Relations appear when the JSON contains
items for those tabs. Use the file tree and filters to narrow the current
tab, then group or sort the results and copy entries or source locations.
The report can show source excerpts and comments when they are present.
The visibility and Static modifier filters apply to methods, properties,
constructors, and global functions. Visibility uses the value in the JSON
and shows missing values as **unspecified**. Constructors are always Non-static.
Global functions, methods, and properties are Static when they carry the
`static` modifier.

### Filter and navigate

| Control | Use |
| --- | --- |
| Name and File | Enter a substring, comma-separated alternatives, or an excluded term prefixed with `!`. |
| File tree | Select a directory or file to narrow the current tab. In File grouping, clicking a group path selects that file. The arrow expands or collapses the group. |
| Class / Interface | Filter by the class categories present in the report, such as Concrete class, abstract, interface, or trait. |
| More options | Select a grouping or language and toggle available source excerpts and comments. |
| Sort by | Order the results by source order, name, or kind. |

HTML generation works offline. The page loads Tailwind CSS and Alpine.js
from CDNs when opened in the browser. The HTML embeds the supplied paths,
declarations, and evidence.

## Exit status

| Status | Meaning |
| --- | --- |
| `0` | Conversion succeeded. |
| `1` | Input, JSON format, or output error. |
| `2` | Invalid command usage. |

The converter accepts UTF-8 and BOM-marked UTF-16 input. It tolerates
surrounding terminal output and skips some malformed entries with a warning.
Warnings appear in the HTML and on stderr.

If a report has declarations but lacks evidence tabs, regenerate the JSON at
level 5 and verify that the relevant rules or relation settings produce results.
When piping, keep tskel in display mode so stdout carries JSON. To diagnose a
conversion failure, save the JSON first and run `tskel-report outline.json`
separately, checking the converter's stderr and exit status.
