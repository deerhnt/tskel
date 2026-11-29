# Skills

The bundled skills help coding assistants choose tskel commands, interpret
output, and use the Python API. Each skill has a `SKILL.md` with a workflow and
links to examples and reference material.

| Skill | When to use it |
| --- | --- |
| [tskel](../skills/tskel/SKILL.md) | Generate outlines, diagrams, or reports. Configure source selection, comments, relations, and regex `find_rules`. |
| [tskel-extend](../skills/tskel-extend/SKILL.md) | Embed tskel in Python, inspect or reuse a native syntax tree, or customize extraction and output. |

Use your coding assistant's skill setup to make the relevant directory under
`skills/` available. Keep the whole directory so the assistant can follow the
references from `SKILL.md`. Install tskel before running the examples.
See [installation](getting_started.md#installation).

Name the skill in your request and include the paths and output you want. For
example, ask `tskel` to outline the Python files under `src/` and save the results
by directory. Ask `tskel-extend` to reuse a native Tree-sitter tree in a Python
program.
