# Generate and save documents

Install tskel with `python -m pip install -e .` from the project directory.
Default source and configuration paths are resolved relative to each program.

| Program | Command from the project directory | Expected result |
| --- | --- | --- |
| [read_json.py](read_json.py) | `python examples/extends/output/read_json.py` | Per-file paths, entry flags, class names, and structured declarations decoded from JSON. |
| [generate_text.py](generate_text.py) | `python examples/extends/output/generate_text.py` | A generated context document. |
| [generate_with_config.py](generate_with_config.py) | `python examples/extends/output/generate_with_config.py` | A Mermaid diagram and generation metadata. |
| [generate_from_yaml.py](generate_from_yaml.py) | `python examples/extends/output/generate_from_yaml.py` | A document using the existing sample YAML. |
| [custom_report.py](custom_report.py) | `python examples/extends/output/custom_report.py` | An `Application report` heading followed by standard file-count and size statistics. |
| [save_partitions.py](save_partitions.py) | `python examples/extends/output/save_partitions.py ./output/tskel` | `index.txt` and documents under `parts/`; matching files are overwritten. |

The generation and report programs explicitly display returned data. The saving program
requires a destination and creates its parent directories. Importing any program
has no parsing, printing, or saving side effects. Absolute program paths work
from other launch directories.

`custom_report.py` injects a `ReportBuilder` subclass through
`create_generator(report_builder=...)`. It calls the standard aggregation once
and changes only the report text, preserving the generated document and metadata.

For unchanged CLI options and custom policies, see the
[extension programs](../extensions/README.md). The generation contract is in
[Python Integration](../../../docs/python/customize_python.md).
