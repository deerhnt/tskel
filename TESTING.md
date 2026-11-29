# TESTING

Python **3.10 or later** is required. Use a Git checkout for the test suite.
The `test` extra installs pytest, build, and the setuptools backend used by the
distribution tests. See
[Requirements and dependencies](README.md#requirements-and-dependencies)
for the complete dependency categories and build-backend requirements.

Use a virtual environment and install the package with its test dependencies
from the `tskel` directory:

```sh
python -m pip install -e ".[test]"
```

## Test levels

Run the following commands from the `tskel` directory.

### Normal tests (default)

The default run excludes tests marked `detailed`:

```sh
python -m pytest -q
```

Specifying the test directory also runs only normal tests:

```sh
python -m pytest tests -q
```

### Detailed tests (full suite)

The full test runs both normal and detailed tests:

```sh
python -m pytest -q -m "detailed or not detailed"
```

To run only the additional detailed-marked tests:

```sh
python -m pytest -q -m detailed
```

### Selecting individual tests

The default filter also applies to explicit files, node IDs, and `-k` selectors.
An explicit `-m` replaces the default expression. Include `not detailed` in a
custom expression if detailed tests must stay excluded.

For example, this runs one detailed case:

```sh
python -m pytest -q -m detailed "tests/test_output_formats.py::test_cli_file_enabled_values_select_default_filename[True-true-text-txt-## source.py]"
```

### Classification and coverage

The normal suite retains supported grammar smoke tests and representative
Python/JavaScript, CLI, output, API, archive, and example coverage. Detailed
includes additional language, format, argument, and example combinations.
The full suite retains the checks moved to detailed.
The general method-spacing test uses a JavaScript fixture.
Normal checks representative Gitignore behavior and CLI argument errors.
Detailed covers additional Gitignore combinations, public-only rejection forms,
comment overrides, diagram CLI combinations, and extension help programs.
Normal public-only CLI examples use Python and JavaScript; additional language
examples run in detailed.

## Focused test runs

The focused commands below select normal cases unless they specify `-m`.
Use `-m "detailed or not detailed"` with any focused selector to include all
matching cases.

Verify release archives separately:

```sh
python -m pytest tests/test_distribution.py -q -m "detailed or not detailed"
```

These checks build a source archive and rebuild its wheel in a temporary copy.
The source archive includes public guides, examples, skills, `TESTING.md`, and
`tskel.yaml` through `MANIFEST.in`. The wheel includes both packages and the
HTML report template. The test suite stays in the Git checkout.

Run the public contracts separately after installing the package with
`python -m pip install -e .`:

```sh
python -m pytest tests/extend_test -q -m "detailed or not detailed"
```

The isolated-process import test checks the installed package without relying
on the project working directory or `PYTHONPATH`.

Run relation tests:

```sh
python -m pytest tests/test_module_structure.py tests/test_relations.py tests/test_inline_relations.py -q
```

Run glob and regex selection, Gitignore, path bases, and discovery checks:

```sh
python -m pytest tests/test_glob_selection.py tests/test_file_processing.py tests/test_enhancements.py -q
```

Run filtering, configuration, and current repository samples:

```sh
python -m pytest tests/test_enhancements.py tests/test_file_processing.py tests/test_configuration_units.py tests/test_samples.py -q
```

Run sample generation with an explicit configuration:

```sh
tskel ./examples/basic --config ./examples/basic/tskel_rules.yaml
tskel --config examples/relations/settings.yaml
```

`--config` loads the selected YAML file; no sibling rules file is loaded
automatically. Relation examples are outside `examples/basic/` and explicitly enable
both call options to exercise all four current class patterns.

## Coverage

- Current CLI/YAML keys, defaults, strict types, generic unknown-key rejection,
  option precedence, filtering, Gitignore, segmentation, and output collisions.
- All supported grammar bindings, source-node selection, comments/docstrings,
  tags, regex matching and original source positions.
- Current `tskel.relation` package, import/export evidence, binding resolution,
  inline calls/construction, grouped references, default-off calls and independent
  class options. Call lines have exactly one leading space. Class blocks end
  with two blank lines, after their reference list when present.
- Current checked-in samples plus temporary Gitignore/configuration fixtures.
- Canonical integration, parser, handler, extraction, coordinator, and output
  imports; supported submodule identity, saved class references, and isolated
  installed-package access.

Tests cover default display output, `--file` filenames and enable values,
YAML output selection, and rejection of unsupported CLI options and YAML keys.
They do not require deleted repository fixtures.

## Output Formats

Run text goldens, diagram goldens, all 19 grammar bindings,
configuration/CLI precedence, binding resolution, escaping, and segmentation:

```sh
python -m pytest tests/test_output_formats.py tests/test_language_styles.py -q -m "detailed or not detailed"
```

Fixtures and reviewed snapshots are under `tests/output_formats/`. Goldens are
not regenerated automatically. The Python tests do not require renderers.
Text and diagram snapshots for `simple` select that style explicitly. Native
`auto` snapshots use separate `native_*` files. Language-neutral layout
assertions select `simple`; native default coverage is in
`test_language_styles.py`. Both styles retain regression coverage.

Language-style tests cover all 19 handlers under both `auto` and an explicit
native style, mixed-language partitions, forced styles across all three formats,
YAML/CLI precedence, selected-parser precedence, simple selection, constructors,
keywords, comments, constants, source defaults and relation placement.
The runnable mixed-language example is `examples/styles/settings.yaml`.

For external syntax checks, install `@mermaid-js/mermaid-cli@12.0.0` in a
temporary tool directory and obtain the PlantUML `1.2025.2` jar. These are
development tools, not Python runtime dependencies. Mermaid's labelled
namespaces require Mermaid 11.15.0 or later. Java is required for PlantUML;
Mermaid CLI requires a compatible headless browser.

```sh
npm install --prefix /tmp/diagram-tools @mermaid-js/mermaid-cli@12.0.0
python tests/output_formats/validate_diagrams.py --output-dir /tmp/diagrams --plantuml-jar /tmp/diagram-tools/plantuml-1.2025.2.jar --mmdc /tmp/diagram-tools/node_modules/.bin/mmdc
```

Use `--java` for a Java executable outside PATH. Use `--puppeteer-config` for an
existing browser, for example a JSON file containing `{"executablePath":
"/usr/bin/chromium"}`. On Windows, use the installed browser path, such as
`C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe`, and
pass the `mmdc.cmd` executable. The validator writes generated sources, checks
PlantUML syntax and renders Mermaid diagrams. It exits nonzero on failure and
can be run in CI; it does not install tools. It covers all grammar bindings,
escaping fixtures, the project source, empty diagrams and segmented output.
It also checks each native parser style and every explicit style using the same
source model, including simple mode.

Output assembly implementations live in `src/tskel/renderers/`, in
`output_renderer.py` and the format-specific `*_output_renderer.py` modules.
Tests use canonical renderer imports and the root `tskel.OutputRenderer` and
`tskel.OutlineFormatter` exports. Graph syntax lives in `output.diagram_notation`.
Directory moves use the same output goldens and CLI tests to verify behavior.

## JSON output

```sh
python -m pytest tests/test_json_output.py tests/test_output_formats.py tests/extend_test -q -m "detailed or not detailed"
tskel --config examples/output_formats/json.yaml --quiet > outline.json
python -m json.tool outline.json
tskel --config examples/output_formats/settings.json --quiet
python examples/extends/output/read_json.py
```

JSON source files remain unsupported inputs. JSON tests cover the output envelope,
detail tiers, write defaults, Unicode, option precedence, extension
boundaries, and early rejection of segmented writes.

## Release checks

GitHub Actions runs the full suite and validates both release archives on Windows
with Python 3.11 and Node.js 22. Run the same checks from the project directory.

```sh
python -m pip install -e ".[test,release]"
python -m pytest -q -m "detailed or not detailed"
python -m build
python -m twine check --strict dist/*
```

Distribution tests build in a disposable copy and rebuild a wheel from the
source archive. They check the version defined in `src/tskel/constant.py`, the Markdown package description, MIT
license metadata/text, public source-archive contents, private-file exclusions,
and local documentation links. The original development directory is not modified
or copied by these tests.

The source archive includes the public guides, examples, and skills. Both
distributions exclude development files, GitHub workflows, generated output, and tests.
The wheel contains the importable packages, both CLI entry points, the HTML
report template, metadata, and license.

Install the built wheel in a fresh virtual environment before publication.
From outside the checkout, run `tskel --help`, `tskel-report --help`, generate
an outline, and run `python -m pip check`.
Installed-package tests use Python's `-I` mode: a
dependency available only through user site-packages is not sufficient.

Publication is separate from preparation. Confirm the intended package-index
name and project URLs before uploading; this repository does not assert that
the `tskel` name is available. Renderer validation is a separate optional check
using the tools above, not part of the Python test suite.
