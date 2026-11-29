"""Collect detached class metadata from existing ASTs through an extension.

Examples:
    python examples/extends/extensions/collect_classes.py examples/basic/sample.py --config examples/basic/tskel.yaml
    python -m examples.extends.extensions.collect_classes examples/basic/sample.py --config examples/basic/tskel.yaml
"""

import sys

from tskel import (
    CliHelpRequested, ExtractionResult, ExtractionTransform, ParsedSource,
    StructureExtractor, generate_from_args,
)
from tskel.models import ClassDeclaration


class ClassCollector(ExtractionTransform):
    """Accumulate detached class declarations with bases and member metadata."""

    def __init__(self) -> None:
        self.classes: list[ClassDeclaration] = []

    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        """Extract class values from the original tree and preserve standard results."""
        structure = StructureExtractor(parsed.handler, comment_types=set()).extract(
            parsed.tree.root_node, parsed.source,
        )
        self.classes.extend(item for item in structure.classes if item.kind == 'class')
        return result


def main() -> None:
    """Reuse CLI options and display values retained by the injected collector."""
    collector = ClassCollector()
    try:
        result = generate_from_args(sys.argv[1:], extraction_transform=collector)
    except CliHelpRequested as error:
        print(error.help_text, end='')
        return

    for declaration in collector.classes:
        print('Class:', declaration.qualified_name)
        if declaration.bases:
            print('  Bases:', ', '.join(declaration.bases))
        for member in declaration.members:
            print('  Member:', member.name, member.type_name)
    print('Processed files:', result.processed_file_count)


if __name__ == '__main__':
    main()
