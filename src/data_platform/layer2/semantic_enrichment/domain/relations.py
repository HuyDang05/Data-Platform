"""Typed semantic relation rules and M05 projection de-duplication."""

from dataclasses import dataclass
from enum import StrEnum

from .subjects import ExactSubject
from .temporal import TimeInterval


class RelationType(StrEnum):
    PLACED = "PLACED"
    RAISED_BY = "RAISED_BY"
    CONCERNS_ORDER = "CONCERNS_ORDER"
    MENTIONS = "MENTIONS"
    MENTIONS_POLICY = "MENTIONS_POLICY"
    ASSESSED_UNDER = "ASSESSED_UNDER"


@dataclass(frozen=True, slots=True)
class SemanticRelation:
    relation_id: str
    relation_type: RelationType
    source: ExactSubject
    target: ExactSubject
    valid: TimeInterval | None
    evidence_root: str
    upstream_relation_id: str | None = None

    def __post_init__(self) -> None:
        if self.source.organization_id != self.target.organization_id:
            raise ValueError("relation endpoints must share an organization")
        if self.source == self.target:
            raise ValueError("semantic relation cannot self-reference")
        if len(self.evidence_root) != 64:
            raise ValueError("relation evidence root must be SHA-256")


def project_or_create(
    proposed: SemanticRelation,
    upstream_by_semantic_key: dict[tuple[str, str, RelationType], str],
) -> SemanticRelation:
    key = (proposed.source.object_id, proposed.target.object_id, proposed.relation_type)
    upstream = upstream_by_semantic_key.get(key)
    if upstream is None:
        return proposed
    return SemanticRelation(
        relation_id=proposed.relation_id,
        relation_type=proposed.relation_type,
        source=proposed.source,
        target=proposed.target,
        valid=proposed.valid,
        evidence_root=proposed.evidence_root,
        upstream_relation_id=upstream,
    )


__all__ = ["RelationType", "SemanticRelation", "project_or_create"]
