# Extend tskel with Python

These runnable programs demonstrate how to extend tskel with Python, including
library integration, custom extraction, and output transforms. They stay separate
from the source samples being analyzed and are grouped by task.

| Directory | Purpose | Programs |
| --- | --- | --- |
| [extensions/](extensions/README.md) | Forward CLI options, inspect native ASTs, collect classes/functions, and inject custom policies. | 7 |
| [parsing/](parsing/README.md) | Inspect native trees, function nodes, and syntax errors. | 3 |
| [analysis/](analysis/README.md) | Reuse parsed trees and extract class/member structures. | 2 |
| [output/](output/README.md) | Generate documents, customize reports, apply configuration, and save partitions. | 6 |

See [basic examples](../basic/README.md) for language samples, [relation examples](../relations/README.md)
for source relationships, and [style examples](../styles/README.md) for signature formatting.

Install tskel from the project directory with `python -m pip install -e .`, then
use the commands in each group's README. All eighteen programs use normal
imports and main guards. Importing them does not run parsing, display, saving,
or the CLI. Absolute program paths also work from other working directories.
