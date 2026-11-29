"""Reuse one tree for configured analysis and individual extractors.

Examples:
    python examples/extends/analysis/reuse_parsed_tree.py
    python -m examples.extends.analysis.reuse_parsed_tree
"""

from pathlib import Path

from tskel import AstWalker, SourceAnalyzer, StructureExtractor, create_handler, parse_source
from tskel.relation.relation_extractor import RelationExtractor
from tskel.relation.relation_models import RelationConfigure


def main() -> None:
    """Parse once, then print outputs derived from the same tree and bytes."""
    path = Path(__file__).resolve().parents[3] / "examples/basic/sample.py"
    handler = create_handler("py")
    parsed = parse_source(path.read_bytes(), handler)
    if parsed.tree.root_node.has_error:
        raise ValueError("The sample source contains syntax errors.")
    analyzer = SourceAnalyzer(handler, extract_structure=True, relation=RelationConfigure(enable=True))
    result = analyzer.analyze(parsed, source_name=str(path))
    print("Configured analysis:", result.class_names)
    root = parsed.tree.root_node
    walk = AstWalker(handler).walk_with_metadata(root, parsed.source)
    structure = StructureExtractor(handler, comment_types=set()).extract(root, parsed.source)
    facts = RelationExtractor(handler).extract(root, parsed.source)
    print("Rendered classes:", walk.class_names)
    for declaration in structure.classes:
        print(declaration.qualified_name, [member.name for member in declaration.members])
    print("Relation facts:", len(facts))


if __name__ == "__main__":
    main()
