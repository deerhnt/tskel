# CLI reference

[Documentation](../README.md) / [Configuration](configuration.md) / CLI reference

Use `tskel [OPTIONS] [PATH ...]` to select sources and override settings for one run. Run `tskel --help` for the command's built-in reference.

## Inputs and settings

| Option | Behavior |
| --- | --- |
| `PATH ...` | Read one or more files or directories. Positional paths replace configured paths. The working directory is the default input. |
| `--config=FILE` | Load an explicit YAML or JSON settings file. Otherwise tskel looks for `tskel.yaml` in the working directory. |
| `--glob=PATTERN` | Include paths matching a wildcard. Repeat for alternatives. Quote patterns so the shell passes them to tskel. |
| `--exclude=REGEX` | Exclude paths matching any supplied regex. Repeat for alternatives. |
| `--filter=TEXT` | Keep files matching class, method, global function, or comment content. Plain values ignore case; `/REGEX/[i]` selects regex mode. |
| `--regexp=REGEX`, `-e REGEX` | Keep files matching a complete Python regular expression in the same content targets. |
| `--gitignore[=BOOL]` | Apply Gitignore rules during directory discovery by default. Use `--gitignore=0` to disable them. |
| `--lang=LANG` | Select a parser by extension, such as `py`, `java`, or `tsx`. Otherwise use the file suffix. |

CLI glob, exclude, literal content-filter, and content-regexp patterns append
to their configured YAML lists. All content queries combine with OR. See
[config precedence](configuration.md#select-files-and-settings) and
[content filters](content_filter.md).

## Declarations and output

| Option | Behavior |
| --- | --- |
| `--public-only`, `--public_only` | Restrict class methods and constructors to public members. |
| `--comment[=BOOL]` | Include documentation comments by default. Use `--comment=0` to omit them. |
| `--comment_scope=SCOPE` | Select `global`, `class`, `method`, or `all`. Repeat the option or use a comma-separated list. |
| `--style=STYLE` | Choose signature layout. The default `auto` follows the parser's language, and `simple` uses a language-neutral outline. |
| `--format=FORMAT` | Choose `text` (default), `mermaid`, `plantuml`, or `json`. |
| `--json`, `--json=compact`, `--json=pretty` | Select compact or indented JSON. Bare `--json` selects compact output. |
| `--json_level=LEVEL`, `--json-level=LEVEL` | Choose JSON detail from 1 to 5. Defaults to 5. |
| `--file[=FILE]` | Write output to a file. Bare `--file` uses the format's default path. |
| `--segment[=MODE]` | Split saved text or diagrams by maximum directory depth (`0`–`5`) or by source file (`file`). Bare `--segment` selects `1`; `0` keeps one document. |
| `--color` | Color text outlines on stdout, including redirected stdout. Saved files stay plain. |
| `--quiet` | Suppress status messages and write summaries. Display output and errors remain available. |
| `-h`, `--help` | Show command help. |

Run the following examples from the project root.

```sh
tskel examples/styles --glob='*.py'
tskel examples --filter="/service/i"
tskel examples/styles/repo.py --format=mermaid
tskel examples --segment=1
tskel examples --segment=file
```

See [output formats](../reports/output_formats.md) for file names, streams,
and [segmented output](../reports/output_segment.md) for depth and file-mode
examples. See [configuration workflows](workflows.md) for more examples.
