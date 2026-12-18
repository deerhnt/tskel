"""Expand content-matched files by 1-hop class relations."""

from enum import Enum
import os

from .result import ExtractionResult
from ..relation.relation_resolver import RelationResolver


class MatchRelationMode(str, Enum):
    """Direction choices accepted by --match-relation."""

    CALLEE = "callee"
    CALLER = "caller"
    ALL = "all"


DEFAULT_MATCH_RELATION: frozenset[MatchRelationMode] = frozenset({
    MatchRelationMode.CALLEE,
    MatchRelationMode.CALLER,
})

_MATCH_RELATION_KINDS: frozenset[str] = frozenset({
    "create_instance",
    "call_instance",
    "call_static",
    "references",
    "inheritance",
})


def parse_match_relation(value: str) -> frozenset[MatchRelationMode]:
    """Parse comma-separated match-relation directions into normalized modes."""
    if not value or not value.strip():
        raise ValueError("match-relation must be a non-empty value (callee, caller, or all)")
    modes: set[MatchRelationMode] = set()
    for part in value.split(","):
        token = part.strip().lower()
        if not token:
            raise ValueError(f"invalid match-relation value {value!r}")
        try:
            mode = MatchRelationMode(token)
        except ValueError as error:
            allowed = ", ".join(item.value for item in MatchRelationMode)
            raise ValueError(f"unsupported match-relation {part.strip()!r}; allowed: {allowed}") from error
        if mode is MatchRelationMode.ALL:
            modes.update(DEFAULT_MATCH_RELATION)
        else:
            modes.add(mode)
    return frozenset(modes)


class MatchRelationExpander:
    """Expand seed matched files by 1-hop resolved class relations."""

    def __init__(self, resolver: RelationResolver | None = None) -> None:
        self._resolver = resolver if resolver is not None else RelationResolver()

    def expand(
        self,
        extracted: list[tuple[ExtractionResult, str]],
        modes: frozenset[MatchRelationMode],
    ) -> list[tuple[ExtractionResult, str]]:
        """Return seed matched files plus 1-hop related files in original order."""
        seed_paths = {
            path.replace(os.sep, "/")
            for result, path in extracted
            if result.content_matches
        }
        if not seed_paths or not modes:
            return [(result, path) for result, path in extracted if result.content_matches]

        include_callee = MatchRelationMode.CALLEE in modes or MatchRelationMode.ALL in modes
        include_caller = MatchRelationMode.CALLER in modes or MatchRelationMode.ALL in modes

        resolved = self._resolver.resolve_match_relations(extracted)
        retained = set(seed_paths)
        for source_path, relations in resolved.items():
            for relation in relations:
                if relation.incoming or relation.kind not in _MATCH_RELATION_KINDS:
                    continue
                target_path = relation.target_file
                if not target_path or target_path == source_path:
                    continue
                if include_callee and source_path in seed_paths:
                    retained.add(target_path)
                if include_caller and target_path in seed_paths:
                    retained.add(source_path)

        return [
            (result, path)
            for result, path in extracted
            if path.replace(os.sep, "/") in retained
        ]
