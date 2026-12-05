# Getting Started

[Documentation](README.md) / Getting Started

Generate your first outline, select sample files, and save the output.

## Installation

Install tskel from the Python package index.

Python **3.10 is the minimum supported version** (`requires-python = ">=3.10"`).

**Normal installation (a virtual environment is recommended):**
```sh
python -m venv .venv
```

Activate the virtual environment using the command for your shell.

| Shell | Command |
| --- | --- |
| PowerShell (Windows) | `.venv\Scripts\Activate.ps1` |
| Command Prompt (Windows) | `.venv\Scripts\activate.bat` |
| bash or zsh (Linux or macOS) | `source .venv/bin/activate` |

```sh
pip install tskel
# Or: pip3 install tskel

tskel --help
```

**Local development (editable):** Run from the tskel project directory in a checkout or extracted source archive.
```sh
python -m pip install -e ".[test]"
```

To install a built release wheel instead, use
`python -m pip install path/to/tskel-0.90-py3-none-any.whl`.
The checkout and source archive include the guides, examples, and skills.
Run the test suite from a Git checkout.
The wheel provides the package and command-line tools. See
[TESTING](../TESTING.md) for tests and release checks.

### Platform requirements

On **Linux**, **Windows**, and **macOS**, installation requires compatible builds of
Tree-sitter and all 18 pinned grammar packages for your Python version,
operating system, and CPU architecture.

### Requirements and dependencies

The authoritative dependency declarations are in [pyproject.toml](../pyproject.toml).
Normal installation installs all runtime dependencies automatically:

| Runtime dependency | Version requirement | Purpose |
| --- | --- | --- |
| `tree-sitter` | `>=0.25.2` | Source parsing and native syntax trees. |
| Tree-sitter grammar bindings | Exact versions pinned in `pyproject.toml` | Language grammars for every supported language, including separate TypeScript and TSX handlers in one binding package. |
| `pathspec` | `>=0.12` | Gitignore pattern matching. |
| `PyYAML` | `>=6.0` | YAML configuration loading. |

All 18 grammar binding packages are required and installed together, even when
`--lang` selects only one language. They are not optional per-language extras.
`tree-sitter>=0.25.2` and the pinned Python grammar both require Python 3.10 or
later; changing only tskel's Python requirement would not enable Python 3.9.

| Development task | Additional dependencies | Installation |
| --- | --- | --- |
| Tests and distribution checks | `pytest>=9`, `build>=1.2`, `setuptools>=77.0.3` | `python -m pip install -e ".[test]"` |
| Building and validating release archives | `build>=1.2`, `twine>=6` | `python -m pip install -e ".[release]"` |

The test extra is not needed to run tskel. Generating diagram source does not
require Java, PlantUML, Node.js, or Mermaid CLI. Rendering diagrams and external
syntax checks need separate tools; see [diagram validation](../TESTING.md#output-formats).

## Generate an outline

Run tskel on the included [Python sample](../examples/basic/sample.py):

```sh
tskel examples/basic/sample.py
```

The operation summary goes to **stderr** and the generated document goes to
**stdout**. The stderr block is:

```text
Completed generating the code outline.

Format: text
Style: auto
Source files: 1 files / 2.03 KB
Source path: examples/basic/sample.py
```

Successful runs exit with code 0 even though stderr contains this summary.
Destination fields appear on stdout only when writing files, after the stderr
block. The size after `/` measures
the selected source files, not the generated output. The `Calculator` section
of the document includes:

```text
class Calculator:
  MAX_RETRIES: Final[int]

  def __init__(self, repo: Repository, logger: Logger) -> None:

  # Return the configured repository.
  @property
  def repository(self) -> Repository:

  # Add two numbers.
  @staticmethod
  def add(a: int, b: int) -> int:

  # Add two numbers.
  @classmethod
  def add2(cls, a: int, b: int) -> int:

  # Multiply two numbers.
  def multiply(self, a: int, b: int) -> int:

  # Reset internal state.
  def _reset(self) -> None:
```

The complete document on stdout also includes file headings, other declarations,
and comment tags. No operation summary or extra summary/body separator is added
to stdout. Documentation comments and built-in tags are configured separately.

Without a configuration file or explicit `--segment`, display is the default.
tskel automatically loads `tskel.yaml` from the working directory when present. This checkout's
[tskel.yaml](../tskel.yaml) lists application defaults, including `file: false`
for display.
See [Configuration](configuration/configuration.md) for
precedence and [Output Formats](reports/output_formats.md) for file output.

## More examples

To save a text outline split by directory, run:

```sh
tskel examples --segment=1
```

`--segment=1` enables the default index `.tskel.txt` and groups the
outlines by the first directory level under `.tskel/`. See [segmented output](reports/output_formats.md#split-a-large-result).

Open a linked file to read its outline.

**Result:**

```text
### Directory Index

.tskel/

- [basic.txt](.tskel/basic.txt)
  RetryPolicy, Calculator, Basic, Calculator, Base,
  Calculator, RetryPolicy
```

Select Python paths with `--glob`, retaining Gitignore. Quote the pattern so
tskel receives it unchanged:

```sh
tskel examples/styles --glob='*.py'
```

The selected sample produces this outline:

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

The glob excludes the Java sample. The source file is unchanged.

For a colored text outline, add `--color`:

```sh
tskel examples/styles/repo.py --color
```

Colors highlight source headings and declaration kinds. They are opt-in,
including when stdout is redirected. File content and non-text formats remain
plain. There is no YAML color setting. See
[Terminal colors](reports/output_formats.md#terminal-colors) for the palette and boundaries.

You can add `--filter` to narrow the glob results with regex. See
[path selection](configuration/configuration.md#glob-and-regex-selection) for details.

More runnable inputs are in [basic language examples](../examples/basic/), [style examples](../examples/styles/),
[Find Rules examples](../examples/find_rules/README.md),
[relation examples](../examples/relations/), and [Python examples](../examples/extends/).
