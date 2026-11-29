"""Extract detached class metadata through the file-based entry point.

Examples:
    python examples/extends/analysis/extract_structure.py
    python -m examples.extends.analysis.extract_structure
"""

from pathlib import Path

from tskel import FileProcessor, create_handler


def main() -> None:
    """Read and parse the file internally, then print detached declarations."""
    path = Path(__file__).resolve().parents[3] / "examples/basic/sample.py"
    result = FileProcessor(create_handler("py"), extract_structure=True).process(str(path))
    for declaration in result.structure.classes:
        print(declaration.qualified_name, [member.name for member in declaration.members])


if __name__ == "__main__":
    main()
