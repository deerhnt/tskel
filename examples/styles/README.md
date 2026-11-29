# Language styles

Run from the `tskel` directory. The examples are parsed, never executed.

```sh
tskel --config examples/styles/settings.yaml
tskel --config examples/styles/settings.yaml --style python
tskel --config examples/styles/settings.yaml --style java --format mermaid
tskel --config examples/styles/settings.yaml --style simple
```

The default `auto` uses each file's selected parser language. Both files contain
`Repo.label`, so their parameter and return-type placement can be compared.
An explicit style applies one layout to both files; source type names remain
unchanged. For example, forcing Java style on Python produces `str label(int
value)`, keeping Python's `str` type name.

`simple` explicitly selects the original output layout. It is not the default.
`format` selects text, PlantUML or Mermaid independently of language style.
These are declaration outlines, not complete compilable programs.

## Select source paths

Run these commands from the tskel project directory:

```sh
tskel examples/styles --glob '*.py'
tskel examples/styles --glob '*.py' --glob '*.java'
tskel examples/styles --glob '*.py' --filter '^repo\.java$'
```

The first command selects `repo.py`; the second selects `repo.py` and
`repo.java`. The third selects no files because glob AND regex must match;
regex cannot restore a glob-rejected file.

Globs match complete paths relative to the input. Quote them to prevent shell
expansion. `*` matches `/` too, so `*.py` also selects nested Python paths.
Globs run before regex rules and preserve Gitignore. Globs alone also preserve
default and configured exclusions. See the
[selection reference](../../docs/configuration/configuration.md#glob-and-regex-selection).
