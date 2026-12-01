"""Public v2 boundary for immutable, reviewed file reads."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Literal, Protocol
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Base64Bytes, Field, field_validator, model_validator

from data_platform.layer1_integration.contracts.v1 import ByteRangeV1
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1.common import (
    AdapterPinV1,
    StrictContract,
)

FileMimeV2 = Literal[
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
]


class FileAssetReadRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)
    adapter_pin: AdapterPinV1
    byte_range: ByteRangeV1 | None = None
    read_policy_version: str = Field(min_length=1, max_length=64)


class PublishedFileSnapshotV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)
    adapter_pin: AdapterPinV1
    provider_file_id: str = Field(min_length=1, max_length=2048)
    provider_version: str = Field(min_length=1, max_length=512)
    provider_modified_at: datetime
    mime_type: FileMimeV2
    size: int = Field(ge=1, le=100 * 1024 * 1024)
    provider_checksum_algorithm: Literal["MD5"] = "MD5"
    provider_checksum: str = Field(pattern=r"^[a-f0-9]{32}$")
    etag: str | None = Field(default=None, max_length=512)

    @field_validator("provider_modified_at")
    @classmethod
    def modified_is_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("provider_modified_at must be timezone-aware")
        return value.astimezone(UTC)

    def binding_material(self) -> dict[str, object]:
        return self.model_dump(mode="json", exclude={"schema_version"})


def immutable_file_binding_digest(snapshot: PublishedFileSnapshotV2) -> str:
    encoded = json.dumps(
        snapshot.binding_material(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(b"L1-FILE-ASSET-V2\0" + encoded).hexdigest()


class ImmutableFileDescriptorV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    snapshot: PublishedFileSnapshotV2
    immutable_binding_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    metadata_observed_at: datetime
    read_policy_version: str = Field(min_length=1, max_length=64)

    @field_validator("metadata_observed_at")
    @classmethod
    def observed_is_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("metadata_observed_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def digest_matches(self) -> ImmutableFileDescriptorV2:
        if self.immutable_binding_digest != immutable_file_binding_digest(self.snapshot):
            raise ValueError("immutable file binding digest mismatch")
        return self


class FileReadHandleV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["FILE_READ_HANDLE"] = "FILE_READ_HANDLE"
    handle_id: UUID
    descriptor: ImmutableFileDescriptorV2

    @model_validator(mode="after")
    def deterministic_handle(self) -> FileReadHandleV2:
        expected = uuid5(NAMESPACE_URL, f"l1-file-v2:{self.descriptor.immutable_binding_digest}")
        if self.handle_id != expected:
            raise ValueError("file handle identity mismatch")
        return self


class FileByteChunkV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["FILE_BYTE_CHUNK"] = "FILE_BYTE_CHUNK"
    handle_id: UUID
    immutable_binding_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_range: ByteRangeV1
    content: Base64Bytes
    checksum_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    eof: bool

    @model_validator(mode="after")
    def content_matches(self) -> FileByteChunkV2:
        expected = self.byte_range.end_exclusive - self.byte_range.start
        if len(self.content) != expected:
            raise ValueError("file chunk length mismatch")
        if hashlib.sha256(self.content).hexdigest() != self.checksum_sha256:
            raise ValueError("file chunk checksum mismatch")
        return self


class PublishedFileAssetReaderV2(Protocol):
    def open_file_v2(self, request: FileAssetReadRequestV2) -> FileReadHandleV2: ...

    def read_file_chunk_v2(
        self, request: FileAssetReadRequestV2, handle: FileReadHandleV2
    ) -> FileByteChunkV2: ...


__all__ = [
    "FileAssetReadRequestV2",
    "FileByteChunkV2",
    "FileMimeV2",
    "FileReadHandleV2",
    "ImmutableFileDescriptorV2",
    "PublishedFileAssetReaderV2",
    "PublishedFileSnapshotV2",
    "immutable_file_binding_digest",
]
