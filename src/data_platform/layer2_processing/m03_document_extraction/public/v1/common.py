"""Strict technical values for the L2-M03 public boundary."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


class AdapterBindingV1(StrictContract):
    key: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=64)
    checksum: Sha256


class SourceBindingV1(StrictContract):
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)
    adapter_pin: AdapterBindingV1


class RawFileProvenanceV1(StrictContract):
    provider_file_id: str = Field(min_length=1, max_length=2048)
    provider_version: str = Field(min_length=1, max_length=512)
    provider_modified_at: datetime
    mime_type: Literal[
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    ]
    validated_format: Literal["PDF", "DOCX", "TXT"]
    size_bytes: int = Field(ge=1, le=100 * 1024 * 1024)
    provider_checksum_algorithm: Literal["MD5"] = "MD5"
    provider_checksum: str = Field(pattern=r"^[a-f0-9]{32}$")
    etag: str | None = Field(default=None, max_length=512)
    raw_file_sha256: Sha256
    raw_file_reference: str = Field(pattern=r"^m03-raw://", max_length=2048)

    @field_validator("provider_modified_at")
    @classmethod
    def modified_is_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("provider_modified_at must be timezone-aware")
        return value.astimezone(UTC)


class ParserProvenanceV1(StrictContract):
    parser_name: Literal["pypdf", "python-docx", "m03-strict-utf8"]
    parser_version: str = Field(min_length=1, max_length=64)
    parser_config_checksum: Sha256
    extraction_policy_id: str = Field(min_length=1, max_length=128)
    extraction_policy_version: str = Field(min_length=1, max_length=64)
    routing_version: Literal["L2-M03-ROUTING-1"] = "L2-M03-ROUTING-1"
    reading_order_version: Literal["L2-M03-ORDER-1"] = "L2-M03-ORDER-1"
    citation_version: Literal["L2-M03-CITATION-1"] = "L2-M03-CITATION-1"
    canonicalization_version: Literal["L2-M03-CANONICAL-JSON-V1"] = "L2-M03-CANONICAL-JSON-V1"


def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(UTC)


__all__ = [
    "AdapterBindingV1",
    "ParserProvenanceV1",
    "RawFileProvenanceV1",
    "SourceBindingV1",
    "utc",
]
