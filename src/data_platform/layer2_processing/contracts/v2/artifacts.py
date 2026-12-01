"""Production-like Layer 2 artifact lifecycle and Layer 3 handoff contracts."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import (
    ProcessingContextV1,
    Sha256,
    StrictContract,
)
from data_platform.layer2_processing.contracts.v1.references import (
    ImmutableArtifactReferenceV1,
    ProvenanceReferenceV1,
)


class ArtifactLifecycleState(StrEnum):
    STAGING = "STAGING"
    STAGED = "STAGED"
    VERIFIED = "VERIFIED"
    COMMITTED = "COMMITTED"
    WAITING_PUBLICATION = "WAITING_PUBLICATION"
    VISIBLE = "VISIBLE"
    QUARANTINED = "QUARANTINED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    DELETED = "DELETED"


class Layer2PublicationState(StrEnum):
    INTERMEDIATE_READY = "INTERMEDIATE_READY"
    WAITING_FOR_REMAINING_MODULES = "WAITING_FOR_REMAINING_MODULES"
    BLOCKED_INCOMPLETE_LAYER2 = "BLOCKED_INCOMPLETE_LAYER2"
    READY_FOR_FINAL_PUBLICATION = "READY_FOR_FINAL_PUBLICATION"
    PUBLISHED = "PUBLISHED"
    PUBLICATION_FAILED = "PUBLICATION_FAILED"


class EncryptionMetadataV2(StrictContract):
    mode: Literal["AES_256_GCM_ENVELOPE"]
    key_version: str = Field(min_length=1, max_length=64)
    wrapped_key: str = Field(min_length=1, max_length=2048)
    wrap_nonce: str = Field(min_length=1, max_length=128)
    content_nonce: str = Field(min_length=1, max_length=128)
    ciphertext_checksum: Sha256


class StageArtifactRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    context: ProcessingContextV1
    artifact: ImmutableArtifactReferenceV1
    provenance: ProvenanceReferenceV1
    producer_module: str = Field(pattern=r"^L2-M0[1-8]$")
    media_type: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(ge=0)
    idempotency_key: Sha256
    retention_class: Literal["TRANSIENT", "STANDARD", "EVIDENCE", "LEGAL_HOLD"] = "STANDARD"


class ArtifactCatalogReferenceV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    catalog_id: Sha256
    organization_id: str = Field(min_length=1, max_length=64)
    artifact: ImmutableArtifactReferenceV1
    producer_module: str = Field(pattern=r"^L2-M0[1-8]$")
    lifecycle_state: ArtifactLifecycleState
    publication_state: Layer2PublicationState
    media_type: str
    plaintext_size: int = Field(ge=0)
    plaintext_checksum: Sha256
    storage_reference: str = Field(min_length=1, max_length=2048)
    encryption: EncryptionMetadataV2
    idempotency_key: Sha256
    retention_class: str
    provenance: ProvenanceReferenceV1
    revision: int = Field(ge=0)
    created_at: datetime
    committed_at: datetime | None = None
    visible_at: datetime | None = None


class Layer3HandoffV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    handoff_id: Sha256
    organization_id: str = Field(min_length=1, max_length=64)
    artifact: ImmutableArtifactReferenceV1
    catalog_id: Sha256
    publication_state: Layer2PublicationState
    contract_version: str = "2.0"
    lineage_root: Sha256
    missing_modules: tuple[Literal["L2-M06", "L2-M07", "L2-M08"], ...] = (
        "L2-M06",
        "L2-M07",
        "L2-M08",
    )
    created_at: datetime


class PublicationAcknowledgementV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    acknowledgement_id: Sha256
    organization_id: str = Field(min_length=1, max_length=64)
    handoff_id: Sha256
    consumer_id: str = Field(min_length=1, max_length=128)
    accepted: bool
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    acknowledged_at: datetime


__all__ = [
    "ArtifactCatalogReferenceV2",
    "ArtifactLifecycleState",
    "EncryptionMetadataV2",
    "Layer2PublicationState",
    "Layer3HandoffV2",
    "PublicationAcknowledgementV2",
    "StageArtifactRequestV2",
]
