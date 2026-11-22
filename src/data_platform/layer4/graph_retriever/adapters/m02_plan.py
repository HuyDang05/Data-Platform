"""Strict M02 graph-directive adapter; missing semantics are never inferred."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..domain.values import Anchor, Direction, Directive, EntityType, QueryFamily, RelationType


def graph_directive_from_mapping(
    value: Mapping[str, Any], *, accepted_producer_contract: bool = False
) -> Directive:
    if not accepted_producer_contract:
        raise RuntimeError("M02 tagged graph directive contract is not accepted")
    required = {"query_family", "anchor", "entity_types", "relation_types", "direction"}
    family = value.get("query_family")
    if family == "PATH":
        required.add("target")
    if set(value) != required:
        raise ValueError("graph directive is missing or carries unknown semantics")

    def anchor(item: object) -> Anchor:
        if not isinstance(item, Mapping) or set(item) != {"entity_type", "stable_id"}:
            raise ValueError("graph anchor must be exact and typed")
        return Anchor(EntityType(str(item["entity_type"])), str(item["stable_id"]))

    target_value = value.get("target")
    return Directive(
        QueryFamily(str(family)),
        anchor(value["anchor"]),
        anchor(target_value) if target_value is not None else None,
        tuple(EntityType(str(item)) for item in value["entity_types"]),
        tuple(RelationType(str(item)) for item in value["relation_types"]),
        Direction(str(value["direction"])),
    )


__all__ = ["graph_directive_from_mapping"]
