"""Inspect native nodes and customize extraction using ordinary CLI options.

Examples:
    python examples/extends/extensions/custom_extraction.py --help
    python examples/extends/extensions/custom_extraction.py examples/basic/sample.py --config examples/basic/tskel.yaml --comment 0
"""

from dataclasses import replace

from tskel import ExtractionResult, ExtractionTransform, ParsedSource
from tskel.cli import main as tskel_main


class SuppressTodoTags(ExtractionTransform):
    """Remove TODO findings from files that declare functions or methods."""

    def transform(self, parsed: ParsedSource, result: ExtractionResult) -> ExtractionResult:
        """Inspect the original tree without reading or parsing the source again."""
        has_functions = any(
            parsed.handler.is_function_node(node)
            for node in parsed.handler.descendants(parsed.tree.root_node)
        )
        if not has_functions:
            return result
        return replace(result, comment_tags=[tag for tag in result.comment_tags if not self._is_todo(tag)])

    def _is_todo(self, tag: str) -> bool:
        """Read the normalized tag header, allowing the optional source-line prefix."""
        name = tag.partition(":")[0].rsplit(" ", 1)[-1]
        return name.upper() == "TODO"


def main() -> None:
    """Forward arguments and inject one reusable extraction policy."""
    tskel_main(extraction_transform=SuppressTodoTags())


if __name__ == "__main__":
    main()
