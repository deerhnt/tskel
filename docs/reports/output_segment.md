# Segmented output

[Documentation](../README.md) / [Reports and output formats](README.md) / Segmented output

Use `--segment` to save a large text outline or diagram as smaller files.
The main file is an index; partition files contain the selected source output.
For a complete single document, use `--segment=0` or leave the setting at its
default of `0`.

Run the examples from the project directory. They write `.tskel.txt` and
files under `.tskel/`, overwriting matching files. Use a disposable copy of
the project or check those destinations before running them.

## Choose a mode

| CLI option | Saved result |
| --- | --- |
| `--segment=0` | One complete document; no partition index. |
| `--segment` or `--segment=1` | Group files by the first directory level. |
| `--segment=2` through `--segment=5` | Group by up to that many directory levels. |
| `--segment=file` | Write one partition for each selected source file. |

`--segment 2` and `--segment file` are also accepted. Explicit `--segment`
enables the format's default file destination when no destination is selected,
even for `--segment=0`. An existing `--output` or YAML `file` destination is
preserved. The automatic choice is reported on stderr unless `--quiet` is set.

The `--quiet` option hides status and write summaries, not the saved files.
Without file output, display mode remains a single complete document. A YAML
`segment` setting alone does not enable file output.

## Directory depth

Depth is the maximum number of parent directory components retained below the
source base. A file in a shallower directory keeps that directory's partition;
a file deeper than the selected depth joins its ancestor's partition. Only
files directly under the base use `_root.txt`. No empty partitions are created.

Select the checked-in `examples/` directory:

```sh
tskel examples --segment=1
```

**Result:**

```text
.tskel.txt
.tskel/
  basic.txt
  extends.txt
  find_rules.txt
  relations.txt
  styles.txt
```

The contents of `.tskel.txt` are:

**Result:**

```text
### Directory Index

.tskel/

- [basic.txt](.tskel/basic.txt)
  RetryPolicy, Calculator, Basic, Calculator, Base,
  Calculator, RetryPolicy

- [extends.txt](.tskel/extends.txt)
  ClassCollector, FunctionCollector, SuppressTodoTags, TextHeaderTransform, AstPrinter,
  ApplicationReportBuilder

- [find_rules.txt](.tskel/find_rules.txt)

- [relations.txt](.tskel/relations.txt)
  Cache, MathUtil, Client, Repo, Validator,
  TypedClient

- [styles.txt](.tskel/styles.txt)
  Repo, Repo
```

The `find_rules.txt` link has no class-name line because its selected sources
contain no classes. Partition links are relative to the index. Class names are
shown in source traversal order and wrap after five names per line.

Change only the depth:

```sh
tskel examples --segment=2
```

**Result:**

```text
.tskel.txt
.tskel/
  basic.txt
  extends/
    analysis.txt
    extensions.txt
    output.txt
    parsing.txt
  find_rules.txt
  relations.txt
  styles.txt
```

The depth-2 index contains:

**Result:**

```text
### Directory Index

.tskel/

- [basic.txt](.tskel/basic.txt)
  RetryPolicy, Calculator, Basic, Calculator, Base,
  Calculator, RetryPolicy

.tskel/extends/

- [analysis.txt](.tskel/extends/analysis.txt)

- [extensions.txt](.tskel/extends/extensions.txt)
  ClassCollector, FunctionCollector, SuppressTodoTags, TextHeaderTransform, AstPrinter

- [output.txt](.tskel/extends/output.txt)
  ApplicationReportBuilder

- [parsing.txt](.tskel/extends/parsing.txt)

.tskel/

- [find_rules.txt](.tskel/find_rules.txt)

- [relations.txt](.tskel/relations.txt)
  Cache, MathUtil, Client, Repo, Validator,
  TypedClient

- [styles.txt](.tskel/styles.txt)
  Repo, Repo
```

`basic/sample.py` remains in `basic.txt` because its parent has only one
component. `extends/analysis/extract_structure.py` moves to
`extends/analysis.txt`. For this `examples/` tree, depths `3`, `4`, and `5`
produce the same partition paths as depth `2`; no selected parent is deeper.

When one file is the only input, its parent is the source base. For example,
`tskel examples/styles/repo.py --segment=2` writes `.tskel/_root.txt`, not
`.tskel/styles.txt`. With multiple inputs, their common ancestor is the base.

## One partition per source file

Use the same directory with file mode:

```sh
tskel examples --segment=file
```

**Result:**

The output includes:

```text
.tskel.txt
.tskel/
  basic/
    sample.py.txt
  extends/
    analysis/
      extract_structure.py.txt
  styles/
    repo.py.txt
```

`.tskel.txt` contains entries such as:

**Result:**

```text
### Directory Index

.tskel/basic/

- [sample.java.txt](.tskel/basic/sample.java.txt)
  RetryPolicy

- [sample.js.txt](.tskel/basic/sample.js.txt)
  Calculator

- [sample.php.txt](.tskel/basic/sample.php.txt)
  Basic, Calculator

- [sample.py.txt](.tskel/basic/sample.py.txt)
  Base, Calculator

- [sample.ts.txt](.tskel/basic/sample.ts.txt)
  RetryPolicy
```

Open `.tskel/styles/repo.py.txt` for that source's outline:

**Result:**

```text
## styles/repo.py

# Python style example without executing application code.
# Store a value.
class Repo:
  LIMIT: int

  def __init__(self, value: int):

  @staticmethod
  def label(value: int) -> str:
```

The original filename and extension are retained, then the output extension is
appended. Thus different source names such as `sample.py` and `sample.js`
produce `sample.py.txt` and `sample.js.txt`, not the same `sample.txt`.
Unlike directory mode, file mode does not use a `_root.txt` partition.

With the smaller `examples/styles` directory as the source base, the index
links directly to `repo.java.txt` and `repo.py.txt`. Use `cat .tskel.txt` to
read the saved index.

![Terminal showing a file-mode index with separate partitions for repo.java and repo.py](../assets/tskel-file-segments.png)

## Change destinations

Use `--output` to choose the index filename. Set `segment_dir` in a YAML
configuration to choose the partition directory. Relative paths start at the
process working directory, not the configuration file's directory.

For example, save this configuration as `segment-example.yaml`:

```yaml
file: false
segment_dir: parts
```

Then run:

```sh
tskel examples/styles/repo.py --config=segment-example.yaml --segment=file --output=output/index.txt
```

**Result:**

```text
output/
  index.txt
parts/
  repo.py.txt
```

The sole input's parent is the source base, so the partition is `repo.py.txt`.
`output/index.txt` links to it relative to the index:

**Result:**

```text
### Directory Index

../parts/

- [repo.py.txt](../parts/repo.py.txt)
  Repo
```

The stdout write summary reports `Output files: 2 files`: the index and one
partition. The operation summary is sent to stderr. Segmented output creates
missing destination directories. See [output streams](output_formats.md#output-streams-and-exit-status)
for the complete message format.

YAML `segment` accepts numeric values `0` through `5`, for example
`segment: 2`; it does not accept `file`. Use CLI `--segment=file` for file
mode. CLI segmentation overrides YAML `segment`.

## Other formats and safety

Text partitions use `.txt`. PlantUML and Mermaid partitions use `.puml` and
`.mmd`; file mode appends that extension to the source filename. For example:

```sh
tskel examples --format=mermaid --segment=file
```

**Result:**

The output includes:

```text
.tskel.mmd
.tskel/basic/sample.py.mmd
.tskel/extends/analysis/extract_structure.py.mmd
.tskel/styles/repo.py.mmd
```

The main diagram is an overview with partition paths in comments. Each
partition is a standalone diagram; edges between partitions are omitted.
Render the Mermaid or PlantUML source with an appropriate renderer.

JSON cannot be written in segmented mode. For example,
`tskel missing.py --format=json --segment=file` fails before source processing
with `JSON output does not support segmented output.` and exit code `1`.
Use `--segment=0` for one JSON file.

Matching destination files are overwritten, including source files if chosen
as destinations. Unplanned files from previous runs are not deleted, so a
directory may contain stale partitions. Review output paths before running.
Planned file/file and file/directory conflicts are rejected before writes.
