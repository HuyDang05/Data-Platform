"""Connector read-reference lifecycle contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .common import AdapterPinV1, SanitizedScopeV1, StrictContract


class PublicConnectionV1(StrictContract):
    host: str | None = Field(default=None, max_length=253)
    port: int | None = Field(default=None, ge=1, le=65535)
    database: str | None = Field(default=None, max_length=256)
    base_url: str | None = Field(default=None, max_length=2048)
    bucket: str | None = Field(default=None, max_length=256)
    drive_id: str | None = Field(default=None, max_length=256)
    server_name: str | None = Field(default=None, max_length=256)


class ConnectorReadReferenceV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    reference_id: UUID
    aggregate_version: int = Field(ge=1)
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    adapter_pin: AdapterPinV1
    public_connection: PublicConnectionV1
    sanitized_scope: SanitizedScopeV1
    credential_ref_id: UUID
    tls_profile_ref_id: str | None = Field(default=None, max_length=128)
    capabilities: tuple[str, ...] = Field(min_length=1)
    issued_at: datetime
    expires_at: datetime
    status: Literal["ACTIVE", "REVOKED", "EXPIRED"]
    revoked_at: datetime | None
    revoke_reason: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def valid_lifecycle(self) -> ConnectorReadReferenceV1:
        if self.expires_at <= self.issued_at:
            raise ValueError("reference expiry must follow issue time")
        has_revoke_metadata = self.revoked_at is not None or self.revoke_reason is not None
        if self.status == "ACTIVE" and has_revoke_metadata:
            raise ValueError("active reference cannot have revoke metadata")
        if self.status == "REVOKED" and (self.revoked_at is None or self.revoke_reason is None):
            raise ValueError("revoked reference requires revoke metadata")
        return self
