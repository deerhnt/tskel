"""Customize rendered text output with ordinary CLI options.

Examples:
    python examples/extends/extensions/custom_output.py --help
    python examples/extends/extensions/custom_output.py examples/basic/sample.py --config examples/basic/tskel.yaml --file context.txt
"""

from tskel import OutputTransform
from tskel.cli import main as tskel_main


class TextHeaderTransform(OutputTransform):
    """Add an application heading without altering diagram syntax."""

    def transform(self, output: str, output_format: str) -> str:
        if output_format == "text":
            return "# Application context\n\n" + output
        return output


def main() -> None:
    """Forward arguments and inject an output policy before display or saving."""
    tskel_main(output_transform=TextHeaderTransform())


if __name__ == "__main__":
    main()
