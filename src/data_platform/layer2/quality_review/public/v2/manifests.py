"""Published M08 manifest projection for Layer 3 (read by L3-M04, the catalog/lineage store)."""

from __future__ import annotations

from typing import Literal, Protocol

from pydantic import Field

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract


class PublishedArtifactEntryV2(StrictContract):
    logical_id: str = Field(min_length=1, max_length=256)
    artifact_id: str = Field(min_length=1, max_length=256)
    version: int = Field(ge=1)
    group_kind: str = Field(min_length=1, max_length=64)
    checksum: Sha256
    size_bytes: int = Field(ge=0)
    producer_module: str = Field(pattern=r"^L2-M0[1-8]$")
    accepted: bool
    retention_class: str = Field(min_length=1, max_length=64)
    evidence_reference_ids: tuple[str, ...] = ()
    source_reference_ids: tuple[str, ...] = ()


class PublishedArtifactGroupV2(StrictContract):
    kind: str = Field(min_length=1, max_length=64)
    required: bool
    applicable: bool
    applicability_proof: str | None = None
    entries: tuple[PublishedArtifactEntryV2, ...]


class PublishedManifestOmissionV2(StrictContract):
    group_kind: str = Field(min_length=1, max_length=64)
    target_id: str = Field(min_length=1, max_length=256)
    reason_code: str = Field(min_length=1, max_length=128)
    omitted_count: int = Field(ge=1)
    omitted_root: Sha256


class PublishedManifestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    manifest_id: str = Field(min_length=1, max_length=128)
    logical_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    organization_id: str = Field(min_length=1, max_length=64)
    root_run_id: str = Field(min_length=1, max_length=128)
    generation: int = Field(ge=0)
    scope_key: str = Field(min_length=1, max_length=256)
    groups: tuple[PublishedArtifactGroupV2, ...]
    omissions: tuple[PublishedManifestOmissionV2, ...] = ()
    content_checksum: Sha256
    lifecycle: Literal["PUBLISHED", "SUPERSEDED", "REVOKED"]

    def materializable_entries(self) -> tuple[PublishedArtifactEntryV2, ...]:
        """Accepted entries of applicable groups in a PUBLISHED manifest (Layer 3 input)."""
        if self.lifecycle != "PUBLISHED":
            return ()
        return tuple(
            entry
            for group in self.groups
            if group.applicable
            for entry in group.entries
            if entry.accepted
        )


class PublishedManifestReadRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    manifest_id: str = Field(min_length=1, max_length=128)
    manifest_version: int = Field(ge=1)
    expected_content_checksum: Sha256
    consumer_module: Literal["L3-M04"] = "L3-M04"


class PublishedManifestReaderV2(Protocol):
    def read(self, request: PublishedManifestReadRequestV2) -> PublishedManifestV2: ...


__all__ = [
    "PublishedArtifactEntryV2",
    "PublishedArtifactGroupV2",
    "PublishedManifestOmissionV2",
    "PublishedManifestReadRequestV2",
    "PublishedManifestReaderV2",
    "PublishedManifestV2",
]
