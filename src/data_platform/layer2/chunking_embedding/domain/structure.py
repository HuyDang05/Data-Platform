"""Stable structural partitions and local anchors."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .canonicalization import domain_hash


class PartitionKind(StrEnum):
    DOCUMENT = "DOCUMENT"
    RECORD = "RECORD"
    SECTION = "SECTION"
    ACCESS = "ACCESS"


@dataclass(frozen=True, slots=True)
class StructuralPartition:
    organization_id: str
    source_ref: str
    access_partition: str
    kind: PartitionKind
    path: tuple[str, ...]
    ordinal: int

    @property
    def key(self) -> str:
        return domain_hash(
            "partition-key:v1",
            {
                "organization_id": self.organization_id,
                "source_ref": self.source_ref,
                "access_partition": self.access_partition,
                "kind": self.kind,
                "path": self.path,
            },
        )


def local_anchor(partition: StructuralPartition, *, element_id: str, relative_ordinal: int) -> str:
    if relative_ordinal < 0:
        raise ValueError("relative ordinal cannot be negative")
    return domain_hash(
        "local-anchor:v1",
        {
            "partition": partition.key,
            "element_id": element_id,
            "relative_ordinal": relative_ordinal,
        },
    )


def partition_by_access(
    items: tuple[tuple[str, str], ...],
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Group consecutive element IDs by access root without crossing ACL boundaries."""
    groups: list[tuple[str, list[str]]] = []
    for element_id, access_root in items:
        if not groups or groups[-1][0] != access_root:
            groups.append((access_root, []))
        groups[-1][1].append(element_id)
    return tuple((root, tuple(ids)) for root, ids in groups)


__all__ = ["PartitionKind", "StructuralPartition", "local_anchor", "partition_by_access"]
