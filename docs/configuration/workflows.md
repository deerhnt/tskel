# Configuration workflows

[Documentation](../README.md) / [Configuration](configuration.md) / Workflows

Run these commands from the project root. Use the [settings reference](configuration.md#settings-reference)
to adapt the checked-in configurations.

## Reuse settings with different inputs

```sh
tskel --config=examples/styles/settings.yaml
tskel examples/styles/repo.py --config=examples/styles/settings.yaml
```

The first command uses the configured input directory and shows both `repo.py`
and `repo.java`. The second overrides the configured paths and shows only
`repo.py`. The explicit configuration still controls settings such as style and
comment scope. Relative input and output paths start from the working directory.

**Result:**

```text
## repo.java

// Java style example without executing application code.
class Repo
  static final int LIMIT

  public Repo(int value)

  public static String label(int value)
```

The second command instead starts at `## repo.py` and uses Python signatures
such as `def label(value: int) -> str:`.

## Narrow a directory in two steps

```sh
tskel examples/styles --glob='*.py' --filter='^repo\.py$'
tskel examples/styles --glob='*.py' --filter='^repo\.java$'
```

The first command selects `repo.py`. The second selects neither file because
the glob and regex inclusion groups must both match. Patterns within a group
are alternatives. CLI patterns append to the matching YAML lists. A regex
inclusion filter bypasses regex exclusions, while Gitignore still applies
during directory traversal. For a single file argument, patterns match its
basename. See [glob and regex selection](configuration.md#glob-and-regex-selection).

The empty selection still succeeds.

**Result:**

```text
Source files: 0 files / 0.00 KB
Source path: examples/styles/
```

## Override output for one run

```sh
tskel --config=examples/output_formats/settings.json --format=text
tskel examples --segment=1
```

The first command uses the JSON settings file and its configured source, but
the CLI selects a text outline. The configured heading is `Source overview`.

**Result:**

```text
# Source overview

## repo.py

# Python style example without executing application code.
# Store a value.
class Repo:
  LIMIT: int
```

The second writes a default index at `.tskel.txt` plus separate outlines under
`.tskel/`, grouped by their first directory component. See
[segmented output](../reports/output_formats.md#split-a-large-result).

## Diagnose an unexpected selection

1. Check the process working directory and which configuration it loads.
2. Check the effective input paths, selected language, and file suffixes.
3. Check glob matches, then regex selection, then Gitignore for directory inputs.
4. Run a known matching file explicitly. If that succeeds while directory
   discovery omits it, check the path relative to the directory input and its
   Gitignore rules.
