"""Exact M04-to-M03 graph materialization task contract."""

from typing import Literal

from pydantic import Field

from .common import NonEmptyString, OrganizationId, Sha256, StrictContract


class GraphMaterializationTaskV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    route_id: NonEmptyString
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    group: Literal["ENTITY_RESOLUTION", "SEMANTIC_ENRICHMENT"]
    producer_module: Literal["L2-M05", "L2-M06"]
    artifact_id: NonEmptyString
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    owner_root: Sha256
    reference_receipt_id: NonEmptyString
    reference_receipt_checksum: Sha256
    checkpoint_cursor: str | None = Field(default=None, max_length=4096)
    deadline_ms: int = Field(default=30_000, ge=100, le=120_000)


class GraphCheckpointAcknowledgmentV1(StrictContract):
    organization_id: OrganizationId
    route_id: NonEmptyString
    page_key: NonEmptyString
    graph_root: Sha256
    page_checksum: Sha256
    next_cursor: str | None = Field(default=None, max_length=4096)


__all__ = ["GraphCheckpointAcknowledgmentV1", "GraphMaterializationTaskV1"]
