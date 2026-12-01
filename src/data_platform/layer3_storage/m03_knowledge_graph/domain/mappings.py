"""Semantic mapping and upstream relation deduplication rules."""

from dataclasses import dataclass

from .errors import GraphDomainError, GraphErrorCode


@dataclass(frozen=True, slots=True)
class SemanticMapping:
    mapping_id: str
    mapping_version: int
    mapping_root: str
    active: bool
    schema_root: str
    policy_root: str
    approval_reference: str | None = None

    def require_active(self) -> None:
        if not self.active:
            raise GraphDomainError(GraphErrorCode.MAPPING_DISABLED, "semantic mapping is disabled")
        if not self.approval_reference:
            raise GraphDomainError(GraphErrorCode.MAPPING_UNKNOWN, "mapping approval is absent")


@dataclass(frozen=True, slots=True)
class SemanticProjection:
    artifact_id: str
    version: int
    checksum: str
    disposition: str
    evidence_root: str
    support_complete: bool
    upstream_relation: str | None = None

    def validate(self) -> None:
        if self.disposition != "ACCEPTED" or not self.support_complete:
            raise GraphDomainError(
                GraphErrorCode.MAPPING_UNKNOWN,
                "semantic projection is not accepted with complete evidence",
            )


def deduplicate_upstream_relations(
    projections: tuple[SemanticProjection, ...],
) -> dict[str, SemanticProjection]:
    result: dict[str, SemanticProjection] = {}
    for projection in projections:
        projection.validate()
        if projection.upstream_relation is not None:
            result.setdefault(projection.upstream_relation, projection)
    return result


__all__ = ["SemanticMapping", "SemanticProjection", "deduplicate_upstream_relations"]
