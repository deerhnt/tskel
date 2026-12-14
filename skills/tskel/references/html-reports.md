# HTML Reports

`tskel-report` ships with tskel and converts tskel JSON into one interactive HTML file.

## Pipe JSON directly

From the project directory, send JSON to the report command on stdin to write
`report.html` in the working directory:

```sh
tskel examples/styles/repo.py --json | tskel-report
```

Keep the first command in display mode. Use `file: false` in the selected configuration and omit CLI `--output` and `--segment`. In display mode, JSON goes to stdout and status messages go to stderr. Keep stderr separate from the pipe and check that both commands succeed.

The converter reads stdin when the input argument is omitted or set to `-`.
Use `-o FILE` / `--output=FILE` to choose another path or `-o -` for stdout. An
existing output file is overwritten. Use `--title="Source overview"` to set the
page title; otherwise the converter uses `meta.title` from the JSON when present.

## Convert saved JSON

```sh
tskel-report outline.json
```

`python -m tskel_report` accepts the same arguments. Conversion needs only the JSON and works offline.

## Review the HTML

Open the file in a browser. Use the file tree and filters to explore declarations and any available Find results, Tags, Exports, and Relations. JSON level 3 or higher includes member detail. The default level 5 can also supply source excerpts, comments, and the extra tabs, depending on the selected inputs and settings. The page loads Tailwind CSS and Alpine.js from CDNs.
