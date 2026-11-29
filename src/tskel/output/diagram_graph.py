"""Project selected declarations and resolved evidence into a class graph."""

import hashlib
import os

from .diagram_models import DiagramEdge, DiagramGraph, DiagramNode
from ..extraction.result import ExtractionResult
from ..relation.relation_models import DisplayRelation, RelationConfigure
from ..relation.relation_resolver import RelationResolver


class DiagramGraphBuilder:
    """Own class identities, binding resolution and diagram-edge filtering."""

    def __init__(self, resolver: RelationResolver | None = None) -> None:
        self._resolver = resolver if resolver is not None else RelationResolver()

    def build(self, files: list[tuple[ExtractionResult, str]], settings: RelationConfigure) -> DiagramGraph:
        nodes = self._nodes(files)
        resolved = self._resolver.resolve_structure(files, settings)
        targets: dict[str, list[DiagramNode]] = {}
        owners: dict[str, list[DiagramNode]] = {}
        for node in nodes:
            owners.setdefault(node.path, []).append(node)
            targets.setdefault(f"{node.path}::{node.declaration.qualified_name}", []).append(node)
        edges: set[DiagramEdge] = set()
        for relations in resolved.values():
            for relation in relations:
                edge = self._edge(relation, owners, targets, settings)
                if edge is not None:
                    edges.add(edge)
        docs = {path.replace(os.sep, "/"): result.structure.documentation for result, path in files}
        return DiagramGraph(tuple(nodes), tuple(sorted(edges)), docs)

    def _nodes(self, files: list[tuple[ExtractionResult, str]]) -> list[DiagramNode]:
        nodes: list[DiagramNode] = []
        identifiers: set[str] = set()
        for result, raw_path in sorted(files, key=lambda item: item[1].replace(os.sep, "/")):
            path = raw_path.replace(os.sep, "/")
            for declaration in sorted(result.structure.classes, key=lambda item: item.start_byte):
                identity = f"{path}::{declaration.qualified_name}"
                base = "c_" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
                identifier = base
                suffix = 1
                while identifier in identifiers:
                    identifier = f"{base}_{suffix}"
                    suffix += 1
                identifiers.add(identifier)
                nodes.append(DiagramNode(identifier, path, declaration))
        return nodes

    def _edge(
        self, relation: DisplayRelation, owners_by_file: dict[str, list[DiagramNode]], targets: dict[str, list[DiagramNode]],
        settings: RelationConfigure,
    ) -> DiagramEdge | None:
        if relation.incoming or relation.kind in {"import", "export"}:
            return None
        kind = relation.kind
        if kind != "inheritance" and (not settings.enable or kind not in settings.class_kinds):
            return None
        target = targets.get(relation.target, [])
        if len(target) != 1:
            return None
        nodes = owners_by_file.get(relation.source_file, [])
        owners = [node for node in nodes if node.path == relation.source_file
                  and node.declaration.start_byte <= relation.start_byte < node.declaration.end_byte]
        if not owners:
            owners = [node for node in nodes if relation.source.startswith(node.declaration.qualified_name + ".")]
        if not owners:
            return None
        owner = min(owners, key=lambda node: node.declaration.end_byte - node.declaration.start_byte)
        return DiagramEdge(owner.identifier, target[0].identifier, kind)

    def partition(self, graph: DiagramGraph, paths: set[str]) -> DiagramGraph:
        """Keep only nodes in the partition and edges whose endpoints both remain."""
        normalized = {path.replace(os.sep, "/") for path in paths}
        nodes = tuple(node for node in graph.nodes if node.path in normalized)
        identifiers = {node.identifier for node in nodes}
        edges = tuple(edge for edge in graph.edges if edge.source in identifiers and edge.target in identifiers)
        docs = {path: text for path, text in graph.documentation.items() if path in normalized}
        return DiagramGraph(nodes, edges, docs)
