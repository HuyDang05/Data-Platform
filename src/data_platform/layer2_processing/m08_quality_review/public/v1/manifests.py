"""Accepted-view artifact manifest and lifecycle contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import ExactRefV1, ReasonCode

ArtifactGroupKind = Literal["RAW", "CURATED", "ENTITIES", "SEMANTIC", "CHUNKS", "EMBEDDINGS"]


class ArtifactEntryV1(StrictContract):
    logical_id: str = Field(min_length=1, max_length=256)
    artifact_id: str = Field(min_length=1, max_length=256)
    artifact_version: int = Field(ge=1)
    artifact_kind: str = Field(min_length=1, max_length=64)
    schema_version: str = Field(min_length=1, max_length=32)
    producer_module: str = Field(pattern=r"^L2-M0[1-8]$")
    staging_catalog_ref: ExactRefV1
    plaintext_checksum: Sha256
    size_bytes: int = Field(ge=0)
    profile_refs: tuple[ExactRefV1, ...] = ()
    evidence_root: Sha256
    provenance_ref: ExactRefV1
    access_policy_ref: ExactRefV1


class ArtifactGroupV1(StrictContract):
    group_id: str = Field(min_length=1, max_length=128)
    kind: ArtifactGroupKind
    required: bool
    applicability_ref: ExactRefV1
    entries: tuple[ArtifactEntryV1, ...]
    entries_root: Sha256


class ManifestOmissionV1(StrictContract):
    target_ref: ExactRefV1
    group_kind: ArtifactGroupKind
    reason_code: ReasonCode
    omitted_count: int = Field(ge=1)
    omitted_root: Sha256
    quality_result_ref: ExactRefV1


class ArtifactManifestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    manifest_id: str = Field(min_length=1, max_length=128)
    logical_manifest_id: str = Field(min_length=1, max_length=128)
    manifest_version: int = Field(ge=1)
    organization_id: str = Field(min_length=1, max_length=64)
    root_run_id: UUID
    generation: int = Field(ge=0)
    workflow_snapshot_ref: ExactRefV1
    input_root: Sha256
    policy_root: Sha256
    manifest_scope_key: Sha256
    parent_manifest_ref: ExactRefV1 | None = None
    artifact_groups: tuple[ArtifactGroupV1, ...] = Field(min_length=1)
    omissions: tuple[ManifestOmissionV1, ...] = ()
    quality_report_ref: ExactRefV1
    review_summary_ref: ExactRefV1
    lineage_root: Sha256
    completeness: Literal["COMPLETE", "PARTIAL"]
    lifecycle: Literal["DRAFT", "COMMITTING", "FAILED_COMMIT", "PUBLISHED", "SUPERSEDED", "REVOKED"]
    content_checksum: Sha256
    created_at: datetime


__all__ = [
    "ArtifactEntryV1",
    "ArtifactGroupKind",
    "ArtifactGroupV1",
    "ArtifactManifestV1",
    "ManifestOmissionV1",
]
