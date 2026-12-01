"""Accepted-view artifact entry/group/omission invariants."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ArtifactEntry:
    logical_id: str
    artifact_id: str
    version: int
    group_kind: str
    checksum: str
    size_bytes: int
    producer_module: str
    accepted: bool
    staging_catalog_id: str | None = None
    retention_class: str = "STANDARD"
    evidence_reference_ids: tuple[str, ...] = ()
    source_reference_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.version < 1 or self.size_bytes < 0 or not self.accepted:
            raise ValueError("manifest entry must be an accepted exact artifact")


@dataclass(frozen=True, slots=True)
class ArtifactGroup:
    kind: str
    required: bool
    applicable: bool
    entries: tuple[ArtifactEntry, ...]
    applicability_proof: str | None = None

    def __post_init__(self) -> None:
        identities: dict[tuple[str, int], str] = {}
        for entry in self.entries:
            key = (entry.logical_id, entry.version)
            if key in identities and identities[key] != entry.checksum:
                raise ValueError("same artifact identity has conflicting checksum")
            identities[key] = entry.checksum


@dataclass(frozen=True, slots=True)
class Omission:
    group_kind: str
    target_id: str
    reason_code: str
    omitted_count: int
    omitted_root: str

    def __post_init__(self) -> None:
        if self.omitted_count < 1:
            raise ValueError("omission must count missing artifacts")


__all__ = ["ArtifactEntry", "ArtifactGroup", "Omission"]
