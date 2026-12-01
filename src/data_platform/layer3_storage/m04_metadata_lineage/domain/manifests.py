"""Immutable manifest registry values and exact replay rules."""

import json
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from typing import Literal

Sha = str
GROUP_KINDS = frozenset(
    {
        "NORMALIZED_TEXT",
        "NORMALIZED_RECORDS",
        "ENTITY_RESOLUTION",
        "SEMANTIC_ARTIFACTS",
        "CHUNK_SETS",
        "EMBEDDING_SETS",
    }
)


def _sha(value: str) -> None:
    if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
        raise ValueError("INVALID_SHA256")


def canonical_hash(domain: str, value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return sha256(domain.encode() + b"\0" + encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class ManifestIdentity:
    organization_id: str
    scope_key: str
    manifest_id: str
    version: int
    checksum: Sha

    def __post_init__(self) -> None:
        if (
            not self.organization_id
            or not self.scope_key
            or not self.manifest_id
            or self.version < 1
        ):
            raise ValueError("INVALID_MANIFEST_IDENTITY")
        _sha(self.checksum)


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    artifact_id: str
    version: int
    group_kind: str
    checksum: Sha
    accepted: bool
    applicable: bool
    producer_module: str | None = None
    source_reference_ids: tuple[str, ...] = ()
    evidence_reference_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.group_kind not in GROUP_KINDS:
            raise ValueError("UNKNOWN_GROUP_KIND")
        if not self.artifact_id or self.version < 1:
            raise ValueError("INVALID_MANIFEST_ENTRY")
        _sha(self.checksum)
        if any(not item for item in (*self.source_reference_ids, *self.evidence_reference_ids)):
            raise ValueError("INVALID_REFERENCE_ID")


@dataclass(frozen=True, slots=True)
class Omission:
    group_kind: str
    target_id: str
    reason_code: str
    count: int
    root: Sha

    def __post_init__(self) -> None:
        if self.group_kind not in GROUP_KINDS or self.count < 1:
            raise ValueError("INVALID_OMISSION")
        _sha(self.root)


@dataclass(frozen=True, slots=True)
class ManifestSnapshot:
    identity: ManifestIdentity
    root_run_id: str
    generation: int
    lifecycle: Literal["PUBLISHED", "SUPERSEDED", "REVOKED"]
    completeness: Literal["COMPLETE", "PARTIAL"]
    quality_report_id: str
    lineage_root: Sha
    entries: tuple[ManifestEntry, ...]
    omissions: tuple[Omission, ...] = ()

    def __post_init__(self) -> None:
        if self.generation < 0 or not self.root_run_id or not self.quality_report_id:
            raise ValueError("INVALID_MANIFEST")
        _sha(self.lineage_root)
        keys = [(item.group_kind, item.artifact_id, item.version) for item in self.entries]
        if len(keys) != len(set(keys)):
            raise ValueError("DUPLICATE_MANIFEST_ENTRY")

    @property
    def materializable_entries(self) -> tuple[ManifestEntry, ...]:
        if self.lifecycle != "PUBLISHED":
            return ()
        return tuple(item for item in self.entries if item.accepted and item.applicable)

    @property
    def omission_count(self) -> int:
        return sum(item.count for item in self.omissions)

    @property
    def entry_root(self) -> str:
        values = [
            (item.group_kind, item.artifact_id, item.version, item.checksum)
            for item in sorted(
                self.materializable_entries,
                key=lambda item: (item.group_kind, item.artifact_id, item.version),
            )
        ]
        return canonical_hash("L3-M04-MANIFEST-ENTRY-ROOT-V1", values)


class RegistrationDecision(StrEnum):
    REGISTERED = "REGISTERED"
    UNCHANGED = "UNCHANGED"
    CONFLICT = "CONFLICT"


def compare_registration(
    current: ManifestSnapshot | None, incoming: ManifestSnapshot
) -> RegistrationDecision:
    if current is None:
        return RegistrationDecision.REGISTERED
    same_slot = (
        current.identity.organization_id,
        current.identity.scope_key,
        current.identity.version,
    ) == (incoming.identity.organization_id, incoming.identity.scope_key, incoming.identity.version)
    if not same_slot or current.identity.manifest_id != incoming.identity.manifest_id:
        return RegistrationDecision.REGISTERED
    return (
        RegistrationDecision.UNCHANGED
        if current.identity.checksum == incoming.identity.checksum
        else RegistrationDecision.CONFLICT
    )


__all__ = [
    "GROUP_KINDS",
    "ManifestEntry",
    "ManifestIdentity",
    "ManifestSnapshot",
    "Omission",
    "RegistrationDecision",
    "canonical_hash",
    "compare_registration",
]
