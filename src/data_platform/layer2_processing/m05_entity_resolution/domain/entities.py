"""Immutable canonical entity snapshots and stable allocation."""

from dataclasses import dataclass

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import EntityType

from .canonicalization import digest


@dataclass(frozen=True, slots=True)
class EntitySnapshot:
    entity_id: str
    entity_type: EntityType
    version: int
    members: tuple[str, ...]
    predecessor: str | None
    checksum: str


def allocate_entity(organization_id: str, anchor_member_id: str, entity_type: EntityType) -> str:
    return f"ent-{digest('entity-allocation', [organization_id, anchor_member_id, entity_type])}"


def snapshot(
    entity_id: str,
    entity_type: EntityType,
    members: tuple[str, ...],
    *,
    version: int = 1,
    predecessor: str | None = None,
) -> EntitySnapshot:
    ordered = tuple(sorted(set(members)))
    if not ordered:
        raise ValueError("entity requires a member")
    checksum = digest("entity-snapshot", [entity_id, entity_type, version, ordered, predecessor])
    return EntitySnapshot(entity_id, entity_type, version, ordered, predecessor, checksum)


def add_member(current: EntitySnapshot, member_id: str) -> EntitySnapshot:
    if member_id in current.members:
        return current
    return snapshot(
        current.entity_id,
        current.entity_type,
        (*current.members, member_id),
        version=current.version + 1,
        predecessor=current.checksum,
    )


__all__ = ["EntitySnapshot", "add_member", "allocate_entity", "snapshot"]
