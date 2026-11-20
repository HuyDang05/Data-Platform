"""Immutable, tenant-scoped identities of L3-M02 owned state."""

from __future__ import annotations

from dataclasses import dataclass
from re import fullmatch

GROUP_PRODUCER = {"CHUNK_SETS": "L2-M07", "EMBEDDING_SETS": "L2-M07"}


def is_sha256(value: str) -> bool:
    return fullmatch(r"[0-9a-f]{64}", value) is not None


def _required(*values: str) -> None:
    if any(not value for value in values):
        raise ValueError("identity values must be non-empty")


def _sha(*values: str) -> None:
    if not all(is_sha256(value) for value in values):
        raise ValueError("checksum must be lowercase sha256")


@dataclass(frozen=True, slots=True)
class OrganizationId:
    value: str

    def __post_init__(self) -> None:
        _required(self.value)
        if len(self.value) > 64:
            raise ValueError("organization id is too long")


@dataclass(frozen=True, slots=True)
class ManifestKey:
    organization_id: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    scope_key: str

    def __post_init__(self) -> None:
        _required(self.organization_id, self.manifest_id, self.scope_key)
        _sha(self.manifest_checksum)
        if self.manifest_version < 1:
            raise ValueError("manifest version must be positive")


@dataclass(frozen=True, slots=True)
class ArtifactKey:
    """Owner artifact identity; same identity/version with another checksum is a conflict."""

    organization_id: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str

    def __post_init__(self) -> None:
        _required(self.organization_id, self.artifact_id)
        _sha(self.artifact_checksum)
        if self.artifact_version < 1:
            raise ValueError("artifact version must be positive")

    @property
    def stable(self) -> tuple[str, str, int]:
        return (self.organization_id, self.artifact_id, self.artifact_version)


@dataclass(frozen=True, slots=True)
class ChunkKey:
    organization_id: str
    chunk_id: str
    chunk_version: int

    def __post_init__(self) -> None:
        _required(self.organization_id, self.chunk_id)
        if self.chunk_version < 1:
            raise ValueError("chunk version must be positive")


@dataclass(frozen=True, slots=True)
class ProfileKey:
    organization_id: str
    profile_root: str

    def __post_init__(self) -> None:
        _required(self.organization_id)
        _sha(self.profile_root)


@dataclass(frozen=True, slots=True)
class VocabularyKey:
    organization_id: str
    profile_root: str
    vocabulary_root: str

    def __post_init__(self) -> None:
        _required(self.organization_id)
        _sha(self.profile_root, self.vocabulary_root)


@dataclass(frozen=True, slots=True)
class PageKey:
    organization_id: str
    manifest_id: str
    manifest_version: int
    group_kind: str
    artifact_id: str
    artifact_version: int
    page_key: str

    def __post_init__(self) -> None:
        _required(self.organization_id, self.manifest_id, self.artifact_id, self.page_key)
        if self.group_kind not in GROUP_PRODUCER:
            raise ValueError("unknown vector group")
        if self.manifest_version < 1 or self.artifact_version < 1:
            raise ValueError("page versions must be positive")


@dataclass(frozen=True, slots=True)
class ScopeKey:
    organization_id: str
    scope_key: str

    def __post_init__(self) -> None:
        _required(self.organization_id, self.scope_key)


__all__ = [
    "GROUP_PRODUCER",
    "ArtifactKey",
    "ChunkKey",
    "ManifestKey",
    "OrganizationId",
    "PageKey",
    "ProfileKey",
    "ScopeKey",
    "VocabularyKey",
    "is_sha256",
]
