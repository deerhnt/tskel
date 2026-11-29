"""Build relation evidence from language-handler syntax results."""

from tree_sitter import Node

from ..language_handlers.language_handler import LanguageHandler
from .relation_models import RelationFact


class RelationSyntax:
    """Convert parsed bindings and stored parameters into relation facts."""

    def __init__(self, handler: LanguageHandler) -> None:
        self._handler = handler

    def file_facts(self, node: Node, source: bytes) -> list[RelationFact]:
        """Attach source positions to import and export syntax supplied by the handler."""
        facts = [RelationFact("import", target, node.start_point.row + 1, node.start_byte,
                              binding=binding, module=module)
                 for target, binding, module in self._handler.get_import_bindings(node, source)]
        facts.extend(self.export_facts(node, source))
        return facts

    def export_facts(self, node: Node, source: bytes) -> list[RelationFact]:
        """Attach source positions to explicit exports supplied by the handler."""
        return [RelationFact("export", target, node.start_point.row + 1, node.start_byte,
                             binding=binding, module=module)
                for target, binding, module in self._handler.get_export_bindings(node, source)]

    def retained_parameters(self, node: Node, source: bytes, owner: str, scope: str) -> list[RelationFact]:
        """Recognize constructor parameter properties that imply field storage."""
        parameters = self._handler.property_parameters(node, source)
        if self._handler.is_class_node(node):
            scope = owner + ".constructor"
        facts: list[RelationFact] = []
        for parameter in parameters:
            binding, type_node = self._handler.property_parameter_binding(parameter, source)
            if binding:
                target = self._handler.get_text(type_node, source).lstrip(": ") if type_node else binding
                facts.append(RelationFact("storage", target, parameter.start_point.row + 1, parameter.start_byte,
                                          scope, binding=binding, target_is_type=type_node is not None,
                                          expression=f"{binding} = {binding}",
                                          source_expression=self._handler.get_text(parameter, source)))
        return facts
