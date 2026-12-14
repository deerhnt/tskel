# Output Formats

[Documentation](../README.md) / [Reports and output formats](README.md) / Output formats

tskel can display or save text outlines, PlantUML diagrams, Mermaid diagrams, and structured JSON.
Run the examples from the `tskel` project directory after following
[Getting Started](../getting_started.md).

## Choose a format and style

Use the output format to select the kind of document and use the style to
control how declaration signatures are written.

| `--format` | Use | Default filename with `--output` |
| --- | --- | --- |
| [`text`](#text-output) | Read a source outline with signatures, comments, and selected evidence. | `.tskel.txt` |
| [`plantuml`](#plantuml-output) | Generate PlantUML class-diagram source for a PlantUML renderer. | `.tskel.puml` |
| [`mermaid`](#mermaid-output) | Generate Mermaid class-diagram source for a Mermaid renderer. | `.tskel.mmd` |
| [`json`](#json-output) | Pass structured declarations and evidence to another program. | `.tskel.json` |

## Text output

Use text to inspect source declarations and signatures. Text is the default
unless the configuration selects a different format. It can include
documentation comments, tags, find results, and relations as configured.

```sh
tskel examples/styles/repo.py --format=text
```

**Result:**

```text
## repo.py

# Python style example without executing application code.
# Store a value.
class Repo:
  LIMIT: int

  def __init__(self, value: int):

  @staticmethod
  def label(value: int) -> str:
```

See the [language examples](../language_examples.md) for other signature styles.

## PlantUML output

PlantUML output starts with `@startuml` and ends with `@enduml`. It groups classes by source file and emits PlantUML syntax for members and available relationships.

Generate a PlantUML class diagram from [examples/basic/sample.java](../../examples/basic/sample.java):

```sh
tskel examples/basic/sample.java --format=plantuml
```

Its generated document is:

```text
@startuml
skinparam classAttributeIconSize 0
hide empty members
package "sample.java" as p_cb6b89aaffadea99 {
  class "RetryPolicy" as c_4cade9e5d7ab34ba {
    + {static} int MAX_RETRIES
    - int retryCount
    - {static} String legacy_client
    + RetryPolicy(Repository repo, Logger logger)
    + void run()
  }
  note top of c_4cade9e5d7ab34ba : Sample Java class for tree-sitter parsing.\n@audit: job queued successfully\n@audit: retry attempt\nafter timeout
}
@enduml
```

## Mermaid output

Mermaid output starts with `classDiagram`. It uses Mermaid namespaces for source files and Mermaid syntax for class members and available relationships.

Generate Mermaid class diagram source for the
[Python style sample](../../examples/styles/repo.py):

```sh
tskel examples/styles/repo.py --format=mermaid --quiet
```

![Mermaid classDiagram source for Repo, showing its file namespace, members, and documentation note](../assets/mermaid-output.png)

For a larger example with multiple classes, use the
[basic Python sample](../../examples/basic/sample.py):

```sh
tskel examples/basic/sample.py --format=mermaid
```

The stderr status says `Format: mermaid`. Stdout contains only the diagram source:

```text
classDiagram
%% sample.py: Sample Python module for tree-sitter parsing.
%% sample.py: TODO: This todo test.
%% sample.py: Print greeting message.
%% sample.py: @audit: track greeting output
%% sample.py: after formatting the recipient.
namespace p_98a15f28da07e9be["sample.py"] {
  class c_80f3f0411802cce7["Base"] {
    <<Abstract>>
    +calculate() -&gt; int*
    +__init__() -&gt; None
  }
  note for c_80f3f0411802cce7 "Base class for demonstration purposes."

  class c_2209f11dba100630["Calculator"] {
    +MAX_RETRIES: Final~int~$
    +__init__(repo: Repository, logger: Logger) -&gt; None
    +repository: Repository
    +add(a: int, b: int) -&gt; int$
    +add2(a: int, b: int) -&gt; int$
    +multiply(a: int, b: int) -&gt; int
    #_reset() -&gt; None
  }
  note for c_2209f11dba100630 "Simple calculator class."
}
```

The `p_...` and `c_...` names are generated identifiers; labels such as
`Calculator` identify the source declarations. The result is source for a
Mermaid renderer, not an image. No renderer is required to generate it.

The [relations example](../../examples/relations/README.md) shows another
kind of diagram output: dependency edges from source evidence.

```sh
tskel --config=examples/relations/settings.yaml --format=mermaid
```

**Result:**

```text
c_49f3ae9048ab9df0 ..> c_61cc21262d92843d : references
c_49f3ae9048ab9df0 ..> c_6e0655226368c2a2 : call_instance
c_553010d616c41042 ..> c_656a1a2e90c769d4 : call_static
c_553010d616c41042 ..> c_6a1bd18c68f90013 : create_instance
```

For example, the last two edges show `Client` calling `MathUtil` and
constructing `Cache`. Match the IDs to the class labels declared above the edges.

## JSON output

Use JSON when another program needs the declarations and evidence as structured data.
The document includes a schema version and a `files` array, whose entries contain
source paths and declarations.

```sh
tskel examples/styles/repo.py --json
```

See the [JSON format guide](json_format.md) for the schema and detail levels.
Use [tskel-report](html_reports.md) to browse the same data as an HTML report.

## Signature styles

`--style` controls declaration and signature conventions independently of
`--format`. The default `auto` uses each file's selected language; `simple`
selects a language-neutral outline. An explicit style such as `python` or `java`
applies its layout to all selected files without changing their parsers or source
type names. Try the [mixed-language style examples](../../examples/styles/README.md).
Supported explicit styles are `c`, `cpp`, `csharp`, `css`, `elixir`, `go`,
`html`, `java`, `javascript`, `kotlin`, `lua`, `php`, `python`, `ruby`, `rust`,
`scala`, `swift`, `tsx`, and `typescript`, in addition to `auto` and `simple`.

For example, compare these commands (the outputs below are excerpts):

```sh
tskel examples/styles/repo.py --style=simple
tskel examples/styles/repo.py --style=python
```

`simple` renders the static method as:

```text
  [public, static] label(value: int) -> str
```

`python` renders the same method as:

```text
  @staticmethod
  def label(value: int) -> str:
```

## Terminal colors

Add `--color` to display a colored text outline:

```sh
tskel examples/styles/repo.py --color
```

Source headings are bold magenta; class, struct, interface, and enum declarations
are bold blue; methods, constructors, and functions are green; properties,
attributes, and constants are yellow. Documentation comments and built-in
comment-tag text use the terminal's faint style (ANSI `2`); its exact appearance
depends on the terminal. Search results and relation evidence stay plain.
Every styled line ends with a reset.

Color is disabled by default and has no YAML setting. `--quiet` hides command
messages without hiding requested colors. Explicit `--color` also emits ANSI
codes when stdout is redirected; omit it when saving redirected plain text.
Status, help, errors, and destination summaries stay plain. `--output` always
saves plain content, including segmented files. JSON, PlantUML, Mermaid,
library results, and output-transform inputs remain free of CLI color codes.

## Save output

Without a setting that selects a file, stdout contains only the generated
document. Operational messages and source statistics go to stderr. `--output`
saves the document, then sends its destination summary to stdout after the
stderr message block. See [Output streams](#output-streams-and-exit-status).
Bare `--output` or `--output=1` selects the format default;
`--output=FILE` selects a filename. YAML uses `file: false`, `file: true`, or
a filename. The checkout's root configuration uses application defaults,
including display output.

Create a disposable destination and save the outline:

```sh
work_dir=$(mktemp -d)
tskel examples/basic/sample.py --output="$work_dir/context.txt"
```

The file `$work_dir/context.txt` contains the document without the status
summary. `work_dir` is a shell variable holding the new temporary directory.
Its contents start with `## sample.py [entry]`; stdout reports the saved output
file, directory, and file count. The operational summary remains on stderr.

## Output streams and exit status

The completion message is `Completed generating the code outline.`.

Redirected stdout and stderr use UTF-8, including on Windows. For example,
`tskel src > outline.txt` preserves Unicode comments and declarations without
depending on the system code page. Files saved with `--output` also use UTF-8.
Terminal output keeps the terminal's encoding.

| Mode | Stderr: first block | Stdout: second block |
| --- | --- | --- |
| Display | Completion message, format/style, source statistics, source paths. | Generated text, JSON, Mermaid, or PlantUML document only. |
| Write | Same operational block. | Output filename, directory, optional partition directory, and output-file count. |

Each block is emitted once. The stderr block is flushed before stdout. File
writes finish before either success block is emitted. No extra summary/body
separator is added to the document.
Stdout ends with two newline characters, leaving one blank line before the shell
prompt. This applies to displayed documents and write summaries. Saved files
and returned Python values keep their original endings.

The stderr summary identifies selected inputs with `Source path`:

```text
Completed generating the code outline.

Format: text
Style: auto
Source files: 1 files / 0.26 KB
Source path: examples/find_rules/sample.py
```

For several inputs, paths appear as an indented list in the order supplied:

```sh
tskel src tests
```

```text
Source paths:
  - src/
  - tests/
```

Paths use forward slashes and have a trailing slash for directories. Paths are
relative to the working directory when possible and absolute across Windows
drives. Text outline headings also use forward slashes.
`--quiet` hides the summary with the other command messages.

In the stderr block, the combined count/size line, such as
`Source files: 1 files / 0.26 KB`, appears directly below `Style`, followed by
the source paths. These source details form one
group. A blank line separates the final source path from the document or write
summary on stdout. Size measures selected
source bytes, not generated output bytes. The stdout write summary contains
only destination fields; it does not repeat source statistics or completion text.

Successful execution returns **exit code 0**, including when stderr is nonempty.
Check the exit code to determine success. Argument errors use stderr and exit
code 2; expected configuration/runtime errors use stderr and exit code 1.
Help is printed to stdout. A failed write does not emit a success summary.

For example, redirect only the generated diagram while keeping messages visible:

```sh
tskel examples/basic/sample.py --format=mermaid > classes.mmd
```

The redirected file begins with `classDiagram`. When using `--output`, stdout
instead describes the saved files. Return-only Python APIs do not print either
block; see [Python Integration](../python/customize_python.md).


### Hide command messages

Use `--quiet` to display only the generated text, JSON, or diagram:

```sh
tskel examples/basic/sample.py --quiet
```

Or set the same default in YAML:

```yaml
quiet: true
```

Quiet mode also hides the stdout write summary. With `--quiet --output`, files
are generated normally and successful runs produce no command output. Errors
and explicitly requested help remain visible; success/failure exit codes do
not change. `--quiet` is a flag without a value. Its omission preserves YAML;
set YAML `quiet: false` to restore messages. The application default is false.
Quiet controls tskel's CLI messages, not printing performed by custom extensions.


## Split a large result

For a detailed walkthrough with directory and file-mode results, see
[Segmented output](output_segment.md).

Segmentation supports text and diagram formats. JSON segmented writes are rejected
before source processing and file creation; display mode always stays unsegmented.

Use `--segment=1` to split the result by the first directory level and save
to the default destination. Run from the project root:

```sh
tskel examples --segment=1
```

The command writes `.tskel.txt` as the index and writes directory outlines
such as `.tskel/styles.txt`. These destinations are overwritten if they already
exist. Use `--output=index.txt` to choose another index filename.

An explicit `--segment` also enables default file output if no destination is
selected, including when YAML has `file: false`. Existing destinations are
preserved. The automatic choice is reported on stderr unless `--quiet` is set.
YAML `segment` alone does not enable saving.

`--segment` selects depth 1 and `--segment=N` selects a maximum depth from 0
through 5. Depth 0 still enables saving but writes a single document. At depth 2,
`basic/sample.py` goes into `.tskel/basic.txt`, while
`extends/analysis/extract_structure.py` goes into `.tskel/extends/analysis.txt`.
Only files directly under the source base go into `_root.txt`. No empty
partitions are created to reach the requested depth.

Use `--segment=file` to write a separate partition for each selected source:

```sh
tskel examples --segment=file
tskel examples --segment=file --output=index.txt
```

The first command writes `.tskel.txt` as the index; the second writes `index.txt`
instead. Both write partitions such as `.tskel/basic/sample.py.txt` and
`.tskel/styles/repo.py.txt`. File mode keeps the relative directory and the
original filename, then appends `.txt`, `.puml`, or `.mmd` for the chosen
format. Set `segment_dir` in YAML to change the partition directory.
Display output always shows one complete document.

This self-contained example copies a sample into two levels of a temporary
directory and writes its index and partitions there:

```sh
work_dir=$(mktemp -d)
mkdir "$work_dir/src"
cp examples/basic/sample.py "$work_dir/sample.py"
cp examples/basic/sample.py "$work_dir/src/sample.py"
cat > "$work_dir/tskel.yaml" <<'YAML'
file: false
segment_dir: segments
comment_tag:
  enable: false
YAML
(
  cd "$work_dir"
  tskel . --segment=1
  cat .tskel.txt
)
```

The index is `$work_dir/.tskel.txt`. Its links point to
`segments/_root.txt` for the root file and `segments/src.txt` for the nested
file. The index lists partition links and class names rather than the source
outlines. Only populated partitions are created.

Class names wrap after every five names. A trailing comma indicates that the
list continues on the next line. For example, an index entry with eleven classes
is formatted as follows:

```text
- [src.txt](../output_formats/segments/src.txt)
  Class1, Class2, Class3, Class4, Class5,
  Class6, Class7, Class8, Class9, Class10,
  Class11
```

The index contains:

```text
### Directory Index

segments/

- [_root.txt](../output_formats/segments/_root.txt)
  Base, Calculator

- [src.txt](../output_formats/segments/src.txt)
  Base, Calculator
```

Depth is relative to the common ancestor of selected inputs. Deeper files are
grouped under the directory at the selected depth. Each diagram partition is
standalone; its index gives a class/dependency overview.

Existing output files are overwritten, even if a selected source file is chosen
as a destination. Use a separate output directory and review destinations before
writing. For single-file output, create the parent directory first. Segmented
output creates missing parent directories and rejects colliding destinations
or file paths that conflict with required directories before writing.
