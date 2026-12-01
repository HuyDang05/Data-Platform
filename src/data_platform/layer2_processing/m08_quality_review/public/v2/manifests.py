"""Published M08 manifest projection for Layer 3 (read by L3-M04, the catalog/lineage store)."""

from __future__ import annotations

from typing import Literal, Protocol

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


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
    quality_report_id: str = Field(min_length=1, max_length=128)
    lineage_root: Sha256
    completeness: Literal["COMPLETE", "PARTIAL"]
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


class PublishedManifestCursorRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    cursor: str | None = Field(default=None, max_length=4096)
    page_size: int = Field(default=100, ge=1, le=500)
    consumer_module: Literal["L3-M04"] = "L3-M04"


class PublishedManifestCursorItemV2(StrictContract):
    manifest_id: str = Field(min_length=1, max_length=128)
    manifest_version: int = Field(ge=1)
    content_checksum: Sha256
    scope_key: str = Field(min_length=1, max_length=256)
    lifecycle: Literal["PUBLISHED", "SUPERSEDED", "REVOKED"]


class PublishedManifestCursorPageV2(StrictContract):
    """``next_cursor`` resumes after the last item (``None`` only when ``items`` is empty);
    a page shorter than ``page_size`` means the consumer has caught up."""

    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    items: tuple[PublishedManifestCursorItemV2, ...] = Field(max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)


class PublishedManifestLifecycleRequestV2(StrictContract):
    """Current lifecycle of manifests L3-M04 already holds (supersede/revoke detection)."""

    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    manifest_ids: tuple[str, ...] = Field(min_length=1, max_length=100)
    consumer_module: Literal["L3-M04"] = "L3-M04"


class PublishedManifestLifecycleItemV2(StrictContract):
    manifest_id: str = Field(min_length=1, max_length=128)
    manifest_version: int = Field(ge=1)
    lifecycle: Literal["PUBLISHED", "SUPERSEDED", "REVOKED"]


class PublishedManifestLifecyclePageV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    #: Unknown or not-yet-published ids are omitted (never fabricated).
    items: tuple[PublishedManifestLifecycleItemV2, ...] = Field(max_length=100)


class PublishedManifestCursorReaderV2(Protocol):
    def list_published(
        self, request: PublishedManifestCursorRequestV2
    ) -> PublishedManifestCursorPageV2: ...

    def read_lifecycles(
        self, request: PublishedManifestLifecycleRequestV2
    ) -> PublishedManifestLifecyclePageV2: ...


__all__ = [
    "PublishedArtifactEntryV2",
    "PublishedArtifactGroupV2",
    "PublishedManifestCursorItemV2",
    "PublishedManifestCursorPageV2",
    "PublishedManifestCursorReaderV2",
    "PublishedManifestCursorRequestV2",
    "PublishedManifestLifecycleItemV2",
    "PublishedManifestLifecyclePageV2",
    "PublishedManifestLifecycleRequestV2",
    "PublishedManifestOmissionV2",
    "PublishedManifestReadRequestV2",
    "PublishedManifestReaderV2",
    "PublishedManifestV2",
]
