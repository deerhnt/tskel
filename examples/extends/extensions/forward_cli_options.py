"""Forward ordinary tskel options without redefining them.

Examples:
    python examples/extends/extensions/forward_cli_options.py --help
    python examples/extends/extensions/forward_cli_options.py examples/basic/sample.py --config examples/basic/tskel.yaml
"""

from tskel.cli import main as tskel_main


def main() -> None:
    """Use the custom program's unchanged command-line arguments."""
    tskel_main()


if __name__ == "__main__":
    main()
