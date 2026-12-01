from typing import Any, Literal

from pydantic import Field

from .common import OrganizationId, Sha256, StrictPublicContract, Text


class LineageSelectorV1(StrictPublicContract):
    mode: Literal["CURRENT", "PINNED_MANIFEST"]
    scope_key: Text
    manifest_id: str | None = Field(default=None, max_length=512)
    manifest_version: int | None = Field(default=None, ge=1)
    manifest_checksum: Sha256 | None = None
    head_token: str | None = Field(default=None, max_length=4096)


class LineageReadRequestV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.lineage-read.v1"] = (
        "data-platform.l3.m04.lineage-read.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: Text
    principal_id: Text
    purpose_code: Text
    selector: LineageSelectorV1
    anchor_kind: Literal[
        "MANIFEST", "ARTIFACT", "ENTITY", "CHUNK", "CLAIM", "CATALOG_OBJECT", "SOURCE_REFERENCE"
    ]
    anchor_id: Text
    direction: Literal["UPSTREAM", "DOWNSTREAM", "BOTH"]
    limit: int = Field(ge=1, le=500)
    max_edges: int = Field(ge=1, le=12)
    cursor: str | None = Field(default=None, max_length=4096)


class LineageNodeV1(StrictPublicContract):
    kind: Literal[
        "MANIFEST",
        "ARTIFACT",
        "CATALOG_OBJECT",
        "EVIDENCE",
        "SOURCE_REFERENCE",
        "L2_RUN",
        "L1_MANIFEST",
    ]
    public_id: Text
    version: int = Field(ge=1)
    checksum: Sha256
    state: Literal["VERIFIED", "PARTIAL", "MISSING", "REVOKED"]
    safe_metadata: dict[str, Any] = Field(default_factory=dict)


class LineageEdgeV1(StrictPublicContract):
    edge_id: Text
    kind: Literal[
        "MATERIALIZED_FROM",
        "SUPPORTED_BY",
        "CITES",
        "DERIVED_FROM",
        "SOURCED_FROM",
        "PRODUCED_BY_RUN",
        "GOVERNED_BY_MANIFEST",
        "SUPERSEDES",
    ]
    from_id: Text
    to_id: Text
    checksum: Sha256
    state: Literal["VERIFIED", "BROKEN", "REVOKED"]
    required: bool
    missing_reason: str | None = Field(default=None, max_length=128)


class LineageReadResultV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.lineage-read-result.v1"] = (
        "data-platform.l3.m04.lineage-read-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: Text
    status: Literal["OK", "NOT_FOUND", "NOT_READY", "DENIED", "FAILED"]
    completeness: Literal["COMPLETE", "PARTIAL", "MISSING"]
    nodes: tuple[LineageNodeV1, ...] = Field(max_length=500)
    edges: tuple[LineageEdgeV1, ...] = Field(max_length=500)
    missing_links: tuple[str, ...] = Field(max_length=100)
    next_cursor: str | None = Field(default=None, max_length=4096)
    safe_error_code: str | None = Field(default=None, max_length=128)


__all__ = [
    "LineageEdgeV1",
    "LineageNodeV1",
    "LineageReadRequestV1",
    "LineageReadResultV1",
    "LineageSelectorV1",
]
