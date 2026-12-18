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
tskel examples/styles --include='*.py'
tskel examples/styles --include='*.java'
```

The first command selects `repo.py`. The second selects neither file because
`repo.java` is absent. Patterns within the glob list are alternatives. CLI
patterns append to configured globs. Exclusions and Gitignore still apply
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

## Extract a target class and its direct relations

Use `--match` to select files by symbol or comment content, and add
`--match-relation` to include their 1-hop class neighborhood without scanning
the whole codebase into the output.

```sh
# Target only: order_service.py
tskel examples/match_relation/python --match="OrderService" --comment=0 --quiet

# Target + direct dependencies (callees and base classes)
tskel examples/match_relation/python --match="OrderService" --match-relation=callee --comment=0 --quiet

# Target + direct callers (impact analysis)
tskel examples/match_relation/python --match="OrderService" --match-relation=caller --comment=0 --quiet

# Target + both directions as a Mermaid class diagram
tskel examples/match_relation/python --match="OrderService" --match-relation --format=mermaid --quiet
```

- `callee` adds `audit_logger.py`, `base_service.py`, and `order_repository.py`.
- `caller` adds `controller.py`.
- Bare `--match-relation` (equivalent to `all` or `callee,caller`) includes both
  directions while omitting 2-hop `db_client.py` and `unrelated.py`.
- Repeat `--match` (or use `/ClassA|ClassB/`) to start from multiple classes.

See [content filters](content_filter.md) and
[match-relation examples](../../examples/match_relation/README.md) for full
details and YAML configuration.

## Diagnose an unexpected selection

1. Check the process working directory and which configuration it loads.
2. Check the effective input paths, selected language, and file suffixes.
3. Check glob matches, then regex selection, then Gitignore for directory inputs.
4. Run a known matching file explicitly. If that succeeds while directory
   discovery omits it, check the path relative to the directory input and its
   Gitignore rules.
