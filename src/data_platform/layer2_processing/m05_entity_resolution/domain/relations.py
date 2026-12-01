"""Typed relation compatibility and temporal validity."""

from datetime import datetime

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import EntityType, RelationType

_ALLOWED = {
    RelationType.PLACED: (EntityType.CUSTOMER, EntityType.ORDER),
    RelationType.RAISED_BY: (EntityType.TICKET_COMPLAINT, EntityType.CUSTOMER),
    RelationType.CONCERNS_ORDER: (EntityType.TICKET_COMPLAINT, EntityType.ORDER),
    RelationType.MENTIONS: (EntityType.DOCUMENT_MENTION, EntityType.CUSTOMER),
    RelationType.COREFERS_WITH: (EntityType.DOCUMENT_MENTION, EntityType.DOCUMENT_MENTION),
    RelationType.MENTIONS_POLICY: (EntityType.DOCUMENT_MENTION, EntityType.DOCUMENT_MENTION),
}


def validate_relation(
    relation_type: RelationType,
    source_type: EntityType,
    target_type: EntityType,
    valid_from: datetime | None = None,
    valid_to: datetime | None = None,
) -> None:
    if _ALLOWED[relation_type] != (source_type, target_type):
        raise ValueError("incompatible relation types")
    if valid_from and valid_to and valid_to < valid_from:
        raise ValueError("reversed relation validity")


__all__ = ["validate_relation"]
