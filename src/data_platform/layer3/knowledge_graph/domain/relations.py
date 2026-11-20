"""Closed graph type and direction rules."""

from dataclasses import dataclass
from enum import StrEnum

from .errors import GraphDomainError, GraphErrorCode


class EntityType(StrEnum):
    CUSTOMER = "CUSTOMER"
    ORDER = "ORDER"
    TICKET_COMPLAINT = "TICKET_COMPLAINT"
    DOCUMENT_MENTION = "DOCUMENT_MENTION"


class RelationType(StrEnum):
    PLACED = "PLACED"
    RAISED_BY = "RAISED_BY"
    CONCERNS_ORDER = "CONCERNS_ORDER"
    MENTIONS = "MENTIONS"
    COREFERS_WITH = "COREFERS_WITH"
    MENTIONS_POLICY = "MENTIONS_POLICY"


ALLOWED_ENDPOINTS: dict[RelationType, tuple[EntityType, EntityType]] = {
    RelationType.PLACED: (EntityType.CUSTOMER, EntityType.ORDER),
    RelationType.RAISED_BY: (EntityType.TICKET_COMPLAINT, EntityType.CUSTOMER),
    RelationType.CONCERNS_ORDER: (EntityType.TICKET_COMPLAINT, EntityType.ORDER),
    RelationType.MENTIONS: (EntityType.DOCUMENT_MENTION, EntityType.CUSTOMER),
    RelationType.COREFERS_WITH: (EntityType.DOCUMENT_MENTION, EntityType.DOCUMENT_MENTION),
    RelationType.MENTIONS_POLICY: (EntityType.DOCUMENT_MENTION, EntityType.DOCUMENT_MENTION),
}


@dataclass(frozen=True, slots=True)
class DirectedRelation:
    relation_id: str
    relation_version: int
    relation_type: RelationType
    source_stable_id: str
    source_type: EntityType
    target_stable_id: str
    target_type: EntityType
    checksum: str

    def __post_init__(self) -> None:
        expected = ALLOWED_ENDPOINTS[self.relation_type]
        if (self.source_type, self.target_type) != expected:
            raise GraphDomainError(
                GraphErrorCode.ENDPOINT_TYPE_MISMATCH,
                "relation endpoint types do not match the allowlist",
            )
        if self.relation_version < 1 or len(self.checksum) != 64:
            raise GraphDomainError(GraphErrorCode.INTEGRITY_CONFLICT, "relation version is invalid")


def validate_endpoints(relation: DirectedRelation, endpoint_types: dict[str, EntityType]) -> None:
    if (
        relation.source_stable_id not in endpoint_types
        or relation.target_stable_id not in endpoint_types
    ):
        raise GraphDomainError(GraphErrorCode.ENDPOINT_MISSING, "relation endpoint is missing")
    if endpoint_types[relation.source_stable_id] != relation.source_type:
        raise GraphDomainError(GraphErrorCode.ENDPOINT_TYPE_MISMATCH, "source type differs")
    if endpoint_types[relation.target_stable_id] != relation.target_type:
        raise GraphDomainError(GraphErrorCode.ENDPOINT_TYPE_MISMATCH, "target type differs")


__all__ = [
    "ALLOWED_ENDPOINTS",
    "DirectedRelation",
    "EntityType",
    "RelationType",
    "validate_endpoints",
]
