"""Immutable source manifest contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .common import (
    AdapterPinV1,
    CanonicalAttributesV1,
    SanitizedScopeV1,
    SourceType,
    StrictContract,
)


class CanonicalItemV1(StrictContract):
    kind: str = Field(min_length=1, max_length=64)
    identity: str = Field(min_length=1, max_length=2048)
    parent_identity: str | None = Field(default=None, max_length=2048)
    ordinal: int | None = Field(default=None, ge=0)
    attributes: CanonicalAttributesV1


class InlineStructureV1(StrictContract):
    storage: Literal["INLINE"] = "INLINE"
    byte_size: int = Field(ge=0, le=10_485_760)
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    items: tuple[CanonicalItemV1, ...]


class ExternalStructureV1(StrictContract):
    storage: Literal["IMMUTABLE_ARTEFACT"] = "IMMUTABLE_ARTEFACT"
    byte_size: int = Field(ge=10_485_761)
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    artefact_uri: str = Field(pattern=r"^artifact://", max_length=2048)


class ManifestProvenanceV1(StrictContract):
    validation_run_id: UUID
    discovery_run_id: UUID
    discovery_attempt: int = Field(ge=1)
    candidate_id: UUID
    config_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    adapter_checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    fingerprint_algorithm: Literal["sha256-canonical-json-v1"] = "sha256-canonical-json-v1"
    validation_policy_version: str = Field(min_length=1)
    discovery_policy_version: str = Field(min_length=1)


class SourceManifestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    source_type: SourceType
    config_version_id: UUID
    config_version_no: int = Field(ge=1)
    config_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    adapter_pin: AdapterPinV1
    sanitized_scope: SanitizedScopeV1
    capabilities: tuple[str, ...]
    protocol_revision: str | None
    discovery_run_id: UUID
    canonical_structure: InlineStructureV1 | ExternalStructureV1
    structure_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    fingerprint_algorithm: Literal["sha256-canonical-json-v1"] = "sha256-canonical-json-v1"
    discovery_policy_version: str = Field(min_length=1, max_length=64)
    change_type: Literal["INITIAL", "NON_BREAKING", "BREAKING", "CONFIG_ONLY"]
    provenance: ManifestProvenanceV1
    generated_at: datetime
    status: Literal["CURRENT", "SUPERSEDED"]
    superseded_at: datetime | None

    @model_validator(mode="after")
    def lifecycle_timestamp_matches_status(self) -> SourceManifestV1:
        if (self.status == "CURRENT") != (self.superseded_at is None):
            raise ValueError("manifest lifecycle timestamp does not match status")
        return self
