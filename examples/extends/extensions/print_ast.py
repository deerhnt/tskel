"""Print the existing native AST directly through an extraction extension.

Examples:
    python examples/extends/extensions/print_ast.py examples/basic/sample.py --config examples/basic/tskel.yaml
    python -m examples.extends.extensions.print_ast examples/basic/sample.py --config examples/basic/tskel.yaml
"""

import sys

from tskel import CliHelpRequested, ExtractionResult, ExtractionTransform, ParsedSource, generate_from_args


class AstPrinter(ExtractionTransform):
    """Display the original native root node without converting or retaining it."""

    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        """Print tree-sitter's native representation and preserve the extraction result."""
        print(parsed.tree.root_node)
        return result


def main() -> None:
    """Forward CLI options and print each native AST from the injected extension."""
    try:
        generate_from_args(sys.argv[1:], extraction_transform=AstPrinter())
    except CliHelpRequested as error:
        print(error.help_text, end='')


if __name__ == '__main__':
    main()
