"""Map M02 planned directives and inherited budgets."""

from typing import Any

from ..domain.catalog import CatalogDirective
from ..domain.references import ExactReference, TypedReference
from ..domain.values import ExecutionBudget


def to_budget(
    value: Any, *, max_depth: int = 12, max_edges: int = 12, limit: int = 100
) -> ExecutionBudget:
    return ExecutionBudget(
        value.remaining_deadline_ms,
        value.port_timeout_ms,
        value.max_attempts,
        value.max_calls,
        value.max_pages,
        max_depth,
        max_edges,
        limit,
    )


def to_catalog_directive(value: Any) -> CatalogDirective:
    return CatalogDirective(
        tuple(value.object_kinds), tuple(value.field_projection), value.limit, value.cursor
    )


def to_typed_reference(value: Any) -> TypedReference:
    reference = ExactReference(value.kind, value.public_id, value.version, value.checksum)
    artifact = ExactReference(
        "ARTIFACT", value.artifact_id, value.artifact_version, value.artifact_checksum
    )
    return TypedReference(
        reference, artifact, tuple(value.evidence_reference_ids), tuple(value.source_reference_ids)
    )


__all__ = ["to_budget", "to_catalog_directive", "to_typed_reference"]
