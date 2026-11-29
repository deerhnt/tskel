"""Collect AST-derived function values through a small extraction extension.

Examples:
    python examples/extends/extensions/collect_functions.py examples/basic/sample.py --config examples/basic/tskel.yaml
    python -m examples.extends.extensions.collect_functions examples/basic/sample.py --config examples/basic/tskel.yaml
"""

import sys

from tskel import CliHelpRequested, ExtractionResult, ExtractionTransform, ParsedSource, generate_from_args
from tskel.models import MemberDeclaration


class FunctionCollector(ExtractionTransform):
    """Accumulate detached function declarations from already parsed source trees."""

    def __init__(self) -> None:
        self.functions: list[MemberDeclaration] = []

    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        """Collect raw function declarations while leaving standard extraction intact."""
        for node in parsed.handler.descendants(parsed.tree.root_node):
            if parsed.handler.is_function_node(node):
                function = parsed.handler.parse_function(node, parsed.source)
                if function is not None:
                    self.functions.append(function)
        return result


def main() -> None:
    """Reuse CLI options and display values retained by the injected collector."""
    collector = FunctionCollector()
    try:
        result = generate_from_args(sys.argv[1:], extraction_transform=collector)
    except CliHelpRequested as error:
        print(error.help_text, end='')
        return

    for function in collector.functions:
        print(f'Function: {function.name} -> {function.type_name}')
        for parameter in function.parameter_declarations:
            print('  Parameter:', parameter.name, parameter.type_name, parameter.default_value)
    print('Processed files:', result.processed_file_count)


if __name__ == '__main__':
    main()
