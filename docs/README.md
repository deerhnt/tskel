# Documentation Index

## Getting started

Generate your first outline and compare results across languages.

- [Project README](../README.md)
- [Getting started](getting_started.md)
- [Language examples](language_examples.md)

## Examples

See what tskel produces and run examples for common tasks.

- [Basic examples](../examples/basic/README.md) — inspect sample source files in several languages.
- [Match relation examples](../examples/match_relation/README.md) — filter by symbol with `--match` and expand to 1-hop callers, callees, and base classes with `--match-relation`.
- [Language examples](language_examples.md) — compare source code and generated outlines across languages.
- [Python extension examples](../examples/extends/README.md) — explore parsing, analysis, generation, and extension hooks.
- [All examples](../examples/) — browse the full collection of sample files and runnable programs.

## Configuration

Choose which files to scan and reuse settings for repeatable runs.

- [Settings reference](configuration/configuration.md)
- [CLI reference](configuration/cli.md)
- [Configuration workflows](configuration/workflows.md)
- [Content filters & match relations](configuration/content_filter.md) — filter by symbols/comments with `--match` and expand 1-hop class relations with `--match-relation`.

## Source inspection

Include documentation comments, built-in tags, named regex matches, and relation evidence in the output.

- [Source inspection](source_inspection/source_inspection.md)
- [Find rules](source_inspection/find_rules.md)

## Reports

Generate text outlines, diagrams, JSON, or interactive HTML reports.

- [Output formats](reports/output_formats.md)
- [Segmented output](reports/output_segment.md)
- [JSON output reference](reports/json_format.md)
- [HTML reports](reports/html_reports.md)

## Extend tskel with Python

Run tskel from Python, reuse parsed trees, or customize extraction and rendering.

- [Customization overview](python/customization_overview.md)
- [Python integration](python/customize_python.md)
- [Extension customization](python/customize_extensions.md)

## Skills

Use the bundled instructions to guide a coding assistant through tskel tasks.

- [Skills guide](skills.md)
