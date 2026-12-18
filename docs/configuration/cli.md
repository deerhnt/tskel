# CLI reference

[Documentation](../README.md) / [Configuration](configuration.md) / CLI reference

Use `tskel [OPTIONS] [PATH ...]` to select sources and override settings for one run. Run `tskel --help` for the command's built-in reference.

## Inputs and settings

| Option | Behavior |
| --- | --- |
| `PATH ...` | Read one or more files or directories. Positional paths replace configured paths. The working directory is the default input. |
| `-c`, `--config=FILE` | Load an explicit YAML or JSON settings file. Otherwise tskel looks for `tskel.yaml` in the working directory. |
| `-i`, `--include=PATTERN` | Include paths matching a wildcard. Repeat for alternatives. Quote patterns so the shell passes them to tskel. |
| `-x`, `--exclude=REGEX` | Exclude paths matching any supplied regex. Repeat for alternatives. |
| `-m`, `--match=TEXT` | Keep files matching class, method, global function, or comment content. Plain values ignore case; `/REGEX/[i]` selects regex mode. |
| `--match-relation[=MODE]` | Expand `--match` files by 1-hop class relations: `callee`, `caller`, or `all` (comma-separated; bare defaults to `all`). |
| `-g`, `--gitignore[=BOOL]` | Apply Gitignore rules during directory discovery by default. Use `--gitignore=0` to disable them. |
| `-l`, `--lang=LANG` | Select a parser by extension, such as `py`, `java`, or `tsx`. Otherwise use the file suffix. |

CLI glob, exclude, literal content-filter, and content-regexp patterns append
to their configured YAML lists. All content queries (`--match`, `--regexp`,
`-e`) combine with OR. `--match-relation` is single-valued (if repeated, the
last value wins; use `callee,caller`, `all`, or bare `--match-relation` for
both directions) and overrides YAML `match_relation`. See
[config precedence](configuration.md#select-files-and-settings) and
[content filters](content_filter.md).

## Declarations and output

| Option | Behavior |
| --- | --- |
| `-P`, `--public-only` | Restrict class methods and constructors to public members. |
| `-C`, `--comment[=BOOL]` | Include documentation comments by default. Use `--comment=0` to omit them. |
| `--comment-scope=SCOPE` | Select `global`, `class`, `method`, or `all`. Repeat the option or use a comma-separated list. |
| `-S`, `--style=STYLE` | Choose signature layout. The default `auto` follows the parser's language, and `simple` uses a language-neutral outline. |
| `-f`, `--format=FORMAT` | Choose `text` (default), `mermaid`, `plantuml`, or `json`. |
| `-j`, `--json` | Select compact JSON. Use `-j=pretty` or `--json=pretty` for indented output. |
| `-d`, `--detail=LEVEL` | Choose JSON detail from 1 to 5. Defaults to 5. |
| `-o`, `--output[=FILE]` | Write output to a file. Bare `--output` uses the format's default path. |
| `-s`, `--segment[=MODE]` | Split saved text or diagrams by maximum directory depth (`0`–`5`) or by source file (`file`). Bare `--segment` selects `1`; `0` keeps one document. |
| `--color` | Color text outlines on stdout, including redirected stdout. Saved files stay plain. |
| `-q`, `--quiet` | Suppress status messages and write summaries. Display output and errors remain available. |
| `-h`, `--help` | Show command help. |

Run the following examples from the project root.

```sh
tskel examples/styles --include='*.py'
tskel examples --match="/service/i"
tskel examples/match_relation/python --match="OrderService" --match-relation=callee
tskel examples/styles/repo.py --format=mermaid
tskel examples --segment=1
tskel examples --segment=file
```

See [output formats](../reports/output_formats.md) for file names, streams,
and [segmented output](../reports/output_segment.md) for depth and file-mode
examples. See [configuration workflows](workflows.md) for more examples.

Place bare `--output`, `--segment`, `--comment`, `--gitignore`, or
`--match-relation` after the paths, or put `--` before the paths (for example,
`tskel -o -- src/`). The same rule applies to short aliases.

Existing scripts can still use `--file`, `--json_level`, `--json-level`,
`--public_only`, `--comment_scope`, `--glob`, `--filter`, `--regexp`, and `-e`.
The help lists the primary options. `--regexp` and `-e` still accept a regular
expression without slash delimiters.
