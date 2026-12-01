"""Immutable raw-envelope and batch-reference contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import BsonValueV1, ProviderObservationV1, SourceBindingV1, utc


class RawEnvelopeV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["RAW_ENVELOPE"] = "RAW_ENVELOPE"
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_run_id: UUID
    snapshot_id: UUID
    command_id: UUID
    semantic_effect_key: Sha256
    fencing_token: int = Field(ge=1)
    source_binding: SourceBindingV1
    provider: ProviderObservationV1
    record_id: Sha256
    typed_id: BsonValueV1
    payload_kind: Literal["BSON_DOCUMENT", "SQL_ROW", "REST_ITEM", "MCP_RESULT"] = "BSON_DOCUMENT"
    raw_document: BsonValueV1
    record_checksum: Sha256
    checksum_algorithm: Literal["L2-M02-RAW-RECORD-SHA256-V1"] = "L2-M02-RAW-RECORD-SHA256-V1"
    batch_id: Sha256
    batch_sequence: int = Field(ge=1)
    input_cursor_digest: Sha256
    source_checkpoint_reference_id: UUID
    source_observed_at: datetime
    ingested_at: datetime

    _observed = field_validator("source_observed_at")(utc)
    _ingested = field_validator("ingested_at")(utc)

    @model_validator(mode="after")
    def document_shape(self) -> RawEnvelopeV1:
        if self.payload_kind != "BSON_DOCUMENT":
            raise ValueError("payload kind is planned but not executable in RawEnvelopeV1")
        if self.raw_document.type != "DOCUMENT":
            raise ValueError("raw_document must be a DOCUMENT")
        return self


class RawEnvelopeBatchReferenceV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_run_id: UUID
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)
    batch_reference_id: UUID
    batch_sequence: int = Field(ge=1)
    artifact: ImmutableArtifactReferenceV1
    record_count: int = Field(ge=0, le=1000)
    canonical_size_bytes: int = Field(ge=0, le=32 * 1024 * 1024)
    batch_checksum: Sha256
    format_version: Literal["M02-RAW-BATCH-1"] = "M02-RAW-BATCH-1"
    checkpoint_reference_id: UUID
    source_observed_from: datetime
    source_observed_to: datetime

    _from = field_validator("source_observed_from")(utc)
    _to = field_validator("source_observed_to")(utc)

    @model_validator(mode="after")
    def artifact_matches(self) -> RawEnvelopeBatchReferenceV1:
        if (
            self.artifact.artifact_kind != "RAW_ENVELOPE_BATCH"
            or self.artifact.artifact_version != 1
        ):
            raise ValueError("artifact must identify a v1 raw-envelope batch")
        if self.artifact.checksum_sha256 != self.batch_checksum:
            raise ValueError("artifact and batch checksum differ")
        if self.source_observed_to < self.source_observed_from:
            raise ValueError("source observation interval is reversed")
        return self


class RawEnvelopeCollectionReferenceV1(StrictContract):
    """Sealed terminal reference for the complete result of one ingestion session."""

    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_run_id: UUID
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)
    session_id: UUID
    root_reference_id: UUID
    artifact: ImmutableArtifactReferenceV1
    page_count: int = Field(ge=0)
    total_record_count: int = Field(ge=0)
    total_canonical_size_bytes: int = Field(ge=0)
    first_page_sequence: int | None = Field(default=None, ge=1)
    last_page_sequence: int | None = Field(default=None, ge=1)
    source_observed_from: datetime | None = None
    source_observed_to: datetime | None = None
    terminal_checkpoint_reference_id: UUID
    ordered_page_root_checksum: Sha256
    format_version: Literal["M02-RAW-COLLECTION-1"] = "M02-RAW-COLLECTION-1"
    sealed: Literal[True] = True

    _collection_from = field_validator("source_observed_from")(utc)
    _collection_to = field_validator("source_observed_to")(utc)

    @model_validator(mode="after")
    def collection_invariants(self) -> RawEnvelopeCollectionReferenceV1:
        if (
            self.artifact.artifact_kind != "RAW_ENVELOPE_COLLECTION"
            or self.artifact.artifact_version != 1
            or self.artifact.checksum_sha256 != self.ordered_page_root_checksum
        ):
            raise ValueError("artifact must identify this v1 raw-envelope collection")
        if self.page_count == 0:
            if self.first_page_sequence is not None or self.last_page_sequence is not None:
                raise ValueError("empty collection cannot expose page bounds")
        elif (self.first_page_sequence, self.last_page_sequence) != (1, self.page_count):
            raise ValueError("collection page sequence must be contiguous from one")
        if (self.source_observed_from is None) != (self.source_observed_to is None):
            raise ValueError("source observation interval must be complete")
        if (
            self.source_observed_from is not None
            and self.source_observed_to is not None
            and self.source_observed_to < self.source_observed_from
        ):
            raise ValueError("source observation interval is reversed")
        return self


__all__ = [
    "RawEnvelopeBatchReferenceV1",
    "RawEnvelopeCollectionReferenceV1",
    "RawEnvelopeV1",
]
