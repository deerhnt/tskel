"""Generate a document without invoking the CLI.

Examples:
    python examples/extends/output/generate_text.py
    python -m examples.extends.output.generate_text
"""

from pathlib import Path

from tskel import create_generator


def main() -> None:
    """Display a document returned by the library."""
    path = Path(__file__).resolve().parents[3] / "examples/basic/sample.py"
    print(create_generator().generate([str(path)]))


if __name__ == "__main__":
    main()
