# Relation output example

Run from the `tskel` project directory after installing the project. The
commands below select `simple` to match the bracketed declaration examples.
Omit `--style simple` to use the new native `auto` styles:

```sh
tskel --config examples/relations/settings.yaml --style simple
```

To run directly from the source checkout without installing the project:

```sh
PYTHONPATH=./src python -m tskel.cli --config examples/relations/settings.yaml --style simple
```

The command parses these source files; it does not execute JavaScript.
`settings.yaml` enables relation output and explicitly enables both call options
to demonstrate all patterns. Calls default to off; construction and references
default to on.
Set any of the four class options to `false` to compare its output.
Field-assignment lines remain hidden.

Relations appear inside the existing declarations. There is no separate Relations
section, category label, or unknown-target diagnostic. Relation output never
includes line numbers.

| YAML category | Visible evidence in the sample |
| --- | --- |
| `include_import` | `client.js` and `typed-client.ts` import `Repo` from `repo.js`. |
| Always included | Exported classes use `export class Client:`, `export class TypedClient:`, and `export class Repo:`. |
| `class.create_instance` | `Client.constructor` shows `new Cache`; module code shows `new Client`, `new TypedClient`, and `new Repo`. |
| `class.call_instance` | `TypedClient.run` shows `call validator.check`; `handleTyped` shows `call service.save`. |
| `class.call_static` | `Client.run` shows `call MathUtil.round`. |
| `class.references` | `TypedClient.constructor` and `TypedClient.setRepo` appear in the target `Repo` class's `[Repo References]` subsection. |

All class options are flat:

```yaml
relation:
  enable: true
  include_import: true
  class:
    create_instance: true
    call_instance: true
    call_static: true
    references: true
```

Untyped member calls use source names without unknown-target labels.
Assignments such as `this.repo = repo` are not printed. Passing
`new Repo()` to `new Client(...)` does not prove a parameter's runtime class.
Class-pattern switches control visibility for both typed and untyped evidence.
The typed sample provides explicit class evidence for storage and temporary use.

Construction and calls use source names only: `new Repo` and `call service.save`.
Known cross-file references appear below the target class members:

```text
export class Repo:
 [public] save()

[Repo References]
client.js
typed-client.ts: TypedClient.constructor, TypedClient.setRepo, handleTyped
```

The heading starts at the left margin, has no trailing colon, and uses the
target class name. Each caller line has no leading spaces.
Each source file appears once. Caller scopes are unique; repeated expressions
and module labels are omitted. Line numbers are never included.
No additional source files are loaded.

Each event has one category, regardless of whether it occurs inside a class or
at module scope. Constructors and setters both contribute to `references`.
Methods and standalone functions both contribute to `call_instance`. No separate
injection option or duplicate construction view remains.

## Class diagrams

Use the same enabled relation patterns to generate both diagram syntaxes:

```sh
tskel --config examples/relations/settings.yaml --format plantuml
tskel --config examples/relations/settings.yaml --format mermaid
```

Files default to `.tskel.puml` and `.tskel.mmd`. Only identified class-to-class
edges appear; module-level events and unresolved targets are omitted. Incoming
references are shown as dependency arrows rather than text subsections.
