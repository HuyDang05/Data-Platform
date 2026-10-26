"""Versioned public boundary for reading reviewed Layer 1 assets."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer1.validation_discovery.contracts.v1.common import (
    AdapterPinV1,
    StrictContract,
)
from data_platform.layer1.validation_discovery.contracts.v1.events import PublishedAssetV1
from data_platform.layer1.validation_discovery.contracts.v1.references import (
    ConnectorReadReferenceV1,
)


class AssetReadDenied(ValueError):
    """Fail-closed public error without provider or credential details."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class ByteRangeV1(StrictContract):
    start: int = Field(ge=0)
    end_exclusive: int = Field(gt=0)

    @model_validator(mode="after")
    def ordered(self) -> ByteRangeV1:
        if self.end_exclusive <= self.start:
            raise ValueError("byte range end must follow start")
        return self


class AssetReadRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)
    adapter_pin: AdapterPinV1
    cursor: str | None = Field(default=None, max_length=4096)
    byte_range: ByteRangeV1 | None = None


class AssetReadProvenanceV1(StrictContract):
    organization_id: str
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str
    adapter_pin: AdapterPinV1
    provider_asset_id: str
    provider_version: str


class StructuredBatchV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["STRUCTURED_BATCH"] = "STRUCTURED_BATCH"
    batch_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    records: tuple[dict[str, Any], ...]
    next_cursor: str | None = Field(default=None, max_length=4096)
    checkpoint: str = Field(min_length=1, max_length=4096)
    source_observed_at: datetime
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    provenance: AssetReadProvenanceV1

    @field_validator("source_observed_at")
    @classmethod
    def observed_at_is_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("source observation time must be timezone-aware")
        return value.astimezone(UTC)


class ImmutableFileDescriptorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    file_id: str = Field(min_length=1, max_length=2048)
    provider_version: str = Field(min_length=1, max_length=512)
    mime_type: Literal[
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    ]
    size: int = Field(ge=0)
    checksum: str | None = Field(default=None, max_length=512)
    etag: str | None = Field(default=None, max_length=512)
    provenance: AssetReadProvenanceV1


class FileReadHandleV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["FILE_READ_HANDLE"] = "FILE_READ_HANDLE"
    handle_id: UUID
    descriptor: ImmutableFileDescriptorV1


class FileByteChunkV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["FILE_BYTE_CHUNK"] = "FILE_BYTE_CHUNK"
    handle_id: UUID
    byte_range: ByteRangeV1
    content: bytes
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    eof: bool


class PublishedAssetReaderV1(Protocol):
    def read_structured_batch(
        self,
        request: AssetReadRequestV1,
        reference: ConnectorReadReferenceV1,
        asset: PublishedAssetV1,
        *,
        page_size: int = 1000,
    ) -> StructuredBatchV1: ...

    def open_file(
        self,
        request: AssetReadRequestV1,
        reference: ConnectorReadReferenceV1,
        asset: PublishedAssetV1,
    ) -> FileReadHandleV1: ...

    def read_file_chunk(
        self,
        request: AssetReadRequestV1,
        reference: ConnectorReadReferenceV1,
        asset: PublishedAssetV1,
        handle: FileReadHandleV1,
    ) -> FileByteChunkV1: ...


def authorize_asset_read(
    request: AssetReadRequestV1,
    reference: ConnectorReadReferenceV1,
    asset: PublishedAssetV1,
    *,
    now: datetime,
) -> None:
    if reference.status != "ACTIVE" or now >= reference.expires_at:
        raise AssetReadDenied("L1-ASSET-REFERENCE-INACTIVE")
    if "READ_PUBLISHED_ASSET" not in reference.capabilities:
        raise AssetReadDenied("L1-ASSET-CAPABILITY-DENIED")
    request_binding = (
        request.organization_id,
        request.source_id,
        request.config_version_id,
        request.manifest_id,
        request.manifest_version,
        request.reference_id,
        request.adapter_pin,
        request.asset_id,
    )
    reference_binding = (
        reference.organization_id,
        reference.source_id,
        reference.config_version_id,
        reference.manifest_id,
        reference.manifest_version,
        reference.reference_id,
        reference.adapter_pin,
        asset.asset_id,
    )
    asset_binding = (
        asset.organization_id,
        asset.source_id,
        asset.config_version_id,
        asset.manifest_id,
        asset.manifest_version,
        reference.reference_id,
        asset.adapter_pin,
        asset.asset_id,
    )
    if request_binding != reference_binding or request_binding != asset_binding:
        raise AssetReadDenied("L1-ASSET-BINDING-MISMATCH")


__all__ = [
    "AssetReadDenied",
    "AssetReadProvenanceV1",
    "AssetReadRequestV1",
    "ByteRangeV1",
    "FileByteChunkV1",
    "FileReadHandleV1",
    "ImmutableFileDescriptorV1",
    "PublishedAssetReaderV1",
    "StructuredBatchV1",
    "authorize_asset_read",
]
