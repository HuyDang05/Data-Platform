"""Allowlisted audit metadata for governed knowledge access."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from .common import Identifier, OrganizationId, SafeCode, Sha256, StrictContract, UtcContract


class AuditSnapshotRefV1(StrictContract):
    scope_key: Identifier
    manifest_id: Identifier
    manifest_version: int = Field(ge=1)


class KnowledgeAccessAuditMetadataV1(UtcContract):
    contract: Literal["data-platform.l4.m01.audit-metadata.v1"] = (
        "data-platform.l4.m01.audit-metadata.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    event_id: UUID
    request_id: UUID
    correlation_id: UUID
    principal_id: Identifier
    organization_id: OrganizationId
    purpose: str = Field(min_length=1, max_length=64)
    policy_decision_id: Identifier | None = None
    policy_checksum: Sha256 | None = None
    snapshot_refs: tuple[AuditSnapshotRefV1, ...] = Field(default=(), max_length=16)
    modalities: tuple[Literal["CURATED", "LEXICAL", "DENSE", "GRAPH", "LINEAGE"], ...] = Field(
        default=(), max_length=7
    )
    safe_asset_ids: tuple[Identifier, ...] = Field(default=(), max_length=100)
    outcome: Literal[
        "ANSWERED",
        "PARTIAL",
        "NO_MATCH",
        "INSUFFICIENT_EVIDENCE",
        "NEEDS_DISAMBIGUATION",
        "DENIED",
        "FAILED",
        "DEADLINE_EXCEEDED",
    ]
    duration_ms: int = Field(ge=0, le=30000)
    mask_count: int = Field(ge=0)
    denial_reason_code: SafeCode | None = None
    occurred_at: datetime

    @field_validator("occurred_at")
    @classmethod
    def occurred_at_is_utc(cls, value: datetime) -> datetime:
        return cls.require_utc(value)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if (self.policy_decision_id is None) != (self.policy_checksum is None):
            raise ValueError("policy decision and checksum must be supplied together")
        if len(self.modalities) != len(set(self.modalities)) or len(self.safe_asset_ids) != len(
            set(self.safe_asset_ids)
        ):
            raise ValueError("audit collections must be unique")
        return self


__all__ = ["AuditSnapshotRefV1", "KnowledgeAccessAuditMetadataV1"]
