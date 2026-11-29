# Basic examples

These sample files demonstrate tskel output for Python, JavaScript, Java, PHP,
and TypeScript. Run the commands from the project root after installing tskel.
tskel parses the samples without executing them.

## Generate an outline

```sh
tskel examples/basic/sample.py --config=examples/basic/tskel.yaml
tskel examples/basic --config=examples/basic/tskel.yaml
```

The first command displays the Python outline. The second processes the sample
files selected by `tskel.yaml`. The configuration enables documentation
comments and built-in comment tags.

## Generate a diagram

```sh
tskel examples/basic/sample.py --format=mermaid
tskel examples/basic/sample.java --format=plantuml
```

These commands display Mermaid and PlantUML source for the selected files.

## Files

| File | Purpose |
| --- | --- |
| [sample.py](sample.py), [sample.js](sample.js), [sample.java](sample.java), [sample.php](sample.php), [sample.ts](sample.ts) | Source files for the examples. |
| [tskel.yaml](tskel.yaml) | Sample source filters and comment settings. |
| [tskel_rules.yaml](tskel_rules.yaml) | Sample regex find rules. |
| [sample_context.md](sample_context.md) | Example outline. |

See [Find rules](../../docs/source_inspection/find_rules.md) for configuring searches and
[Output formats](../../docs/reports/output_formats.md) for saving output.
