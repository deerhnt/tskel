"""Consume a result in Python while reusing both example policies.

Examples:
    python examples/extends/extensions/generate_in_process.py --help
    python examples/extends/extensions/generate_in_process.py examples/basic/sample.py --config examples/basic/tskel.yaml --comment 0
"""

import sys

from tskel import CliHelpRequested, generate_from_args

from custom_output import TextHeaderTransform
from custom_extraction import SuppressTodoTags


def main() -> None:
    """Generate without implicit output I/O, then explicitly display the result."""
    try:
        result = generate_from_args(
            sys.argv[1:],
            extraction_transform=SuppressTodoTags(),
            output_transform=TextHeaderTransform(),
        )
    except CliHelpRequested as exc:
        print(exc.help_text, end="")
        return
    print(result.document)
    print("Processed files:", result.processed_file_count)


if __name__ == "__main__":
    main()
