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


__all__ = ["PartitionKind", "StructuralPartition", "local_anchor"]
