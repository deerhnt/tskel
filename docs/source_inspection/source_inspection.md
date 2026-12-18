# Source Inspection

[Documentation](../README.md) / Source Inspection

tskel can add documentation comments, built-in comment tags, custom regex
matches, and optional relation evidence to its output. Run the examples from
the `tskel` project directory after following [Getting Started](../getting_started.md).

## Comments and tags

Documentation comments are controlled by `comment.enable`, `comment.scope`,
`--comment`, and `--comment-scope`. Built-in tags are independent: YAML
`comment_tag.enable` controls the tag section, and
`comment_tag.disable_lines` controls its line numbers. The supported tags are
TODO, FIXME, REVIEW, HACK, XXX, and NOTE. Recognized Python docstrings can
also supply comment content.

The `comment.scope` values select documentation attached to these declarations:

| Scope | Included documentation |
| --- | --- |
| `global` | Modules and top-level functions. |
| `class` | Classes and class-level constants. |
| `method` | Methods and constructors. |
| `all` | All supported documentation scopes. |

For example, this disables documentation comments while retaining the tag
settings from the checkout's default configuration:

```sh
tskel examples/basic/sample.py --comment=0
```

The displayed document still contains this tag section excerpt:

```text
### Comment Tags

L4 - TODO: This todo test.
L7 - TODO: This todo test.
L8 - FIXME: This fix test.
L9 - REVIEW: This review test.
L10 - HACK: This hack test.
L11 - XXX: This xxx test.
L12 - NOTE: This note test.
```

Set `comment_tag.enable: false` in the selected YAML file to hide that section,
or set `comment_tag.disable_lines: true` to keep the tags without line numbers.

To include class documentation without method documentation, run:

```sh
tskel examples/basic/sample.py --comment-scope=class
```

**Result:**

```text
# Simple calculator class.
class Calculator:
  MAX_RETRIES: Final[int]

  def __init__(self, repo: Repository, logger: Logger) -> None:

  @property
  def repository(self) -> Repository:

  @staticmethod
  def add(a: int, b: int) -> int:
```

With `--comment=0`, that documentation comment is omitted; the independent
comment-tag section above remains visible.

## Find Rules

**Find Rules (`find_rules`)** adds named regex search results to the text outline.
Use it to collect audit comments, debug calls, or selected identifiers. Rules
are configured in YAML and can be disabled individually with `enabled: false`.

Read the [Find Rules guide](find_rules.md) for a quick start, all rule settings,
search targets, actual input/output examples, disabling, and troubleshooting.
The [example files](../../examples/find_rules/README.md) include Python and
JavaScript inputs with mixed enabled/disabled rules and an all-disabled setup.

## Relations

Relations are disabled by default and configured in YAML. Enabling them can
show imports, construction, calls, and incoming class references inside text
output. The sample explicitly enables all four class categories. These YAML
settings have no CLI equivalents:

| YAML setting | Default | Behavior when `relation.enable` is true |
| --- | --- | --- |
| `relation.enable` | `false` | `true` enables relation analysis. |
| `relation.include_import` | `true` | Includes import evidence. |
| `relation.class.create_instance` | `true` | Shows object construction, such as `new Cache`. |
| `relation.class.call_instance` | `false` | Shows instance calls, such as `call validator.check`. |
| `relation.class.call_static` | `false` | Shows known-class calls, such as `call MathUtil.round`. |
| `relation.class.references` | `true` | Shows known incoming class references. |

Set individual options to `false` to hide that category. Export information is
shown independently of `relation.enable`. For a minimal enabled configuration:

```yaml
relation:
  enable: true
  class:
    call_instance: true
    call_static: true
```

Unspecified fields retain their defaults. To run the complete sample:

```sh
tskel --config=examples/relations/settings.yaml --style=simple
```

The result processes the three files in [examples/relations](../../examples/relations/).
The `Client` excerpt includes:

```text
export class Client:
 constructor(repo)
  new Cache

 [public] setRepo(repo)

 [public] run(order, validator)
 call validator.check
 call MathUtil.round
```

The `Repo` declaration includes incoming references:

```text
export class Repo:
 [public] save()

[Repo References]
client.js
typed-client.ts: TypedClient.constructor, TypedClient.setRepo, handleTyped
```

The same run shows an import and a typed instance call in the TypeScript file:

**Result:**

```text
## typed-client.ts

import {Repo} from "./repo.js";

class Validator:
 [public] check(order: string)


export class TypedClient:
 constructor(repo: Repo)

 [public] setRepo(repo: Repo)

 [public] run(order: string, validator: Validator)
 call validator.check
```

See the [relation example guide](../../examples/relations/README.md)
for the source and result for each category.

`create_instance` and `references` default to true within an enabled relation
configuration; instance and static calls default to false. Only selected source
files are analyzed. Relation output does not execute code or read unselected
imports, and unresolved targets are not presented as proven links. For diagrams,
identified class-to-class relations become dependency edges. See
[Output Formats](../reports/output_formats.md) for diagram examples.

`relation.enable` controls whether relation evidence is **displayed** in the
output. To **retain** 1-hop related files around `--match` targets without
turning on inline relation lines, use `--match-relation` (or YAML
`match_relation`); the two features work independently and can be combined when
you want both expanded file selection and inline relation details. See
[Content filters](../configuration/content_filter.md#expand-matched-files-with---match-relation).
