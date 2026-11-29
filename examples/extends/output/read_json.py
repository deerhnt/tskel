"""Read structured source metadata using ordinary CLI options.

Examples:
    python examples/extends/output/read_json.py
    python -m examples.extends.output.read_json
"""

import json
from pathlib import Path

from tskel import generate_from_args


def main() -> None:
    """Generate JSON without file output, then display its per-file fields."""
    source = Path(__file__).resolve().parents[3] / 'examples' / 'basic' / 'sample.py'
    result = generate_from_args([str(source), '--format', 'json'])
    for file in json.loads(result.document)['files']:
        print(f"File: {file['path']}")
        print(f"Entry point: {file['is_entry']}")
        print('Classes: ' + ', '.join(file['class_names']))
        for declaration in file['declarations']:
            print(f"{declaration['kind']}: {declaration['qualified_name']}")


if __name__ == '__main__':
    main()
