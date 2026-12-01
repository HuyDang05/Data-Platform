"""Public immutable document and element contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .citations import CitationLocatorV1
from .common import AdapterBindingV1, ParserProvenanceV1, utc


class DocumentVersionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["DOCUMENT_VERSION"] = "DOCUMENT_VERSION"
    document_version_id: Sha256
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_run_id: UUID
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)
    adapter_pin: AdapterBindingV1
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
    parser_name: Literal["pypdf", "python-docx", "m03-strict-utf8"]
    parser_version: str = Field(min_length=1, max_length=64)
    parser_config_checksum: Sha256
    extraction_policy_id: str = Field(min_length=1, max_length=128)
    extraction_policy_version: str = Field(min_length=1, max_length=64)
    routing_version: Literal["L2-M03-ROUTING-1"] = "L2-M03-ROUTING-1"
    reading_order_version: Literal["L2-M03-ORDER-1"] = "L2-M03-ORDER-1"
    citation_version: Literal["L2-M03-CITATION-1"] = "L2-M03-CITATION-1"
    canonicalization_version: Literal["L2-M03-CANONICAL-JSON-V1"] = "L2-M03-CANONICAL-JSON-V1"
    completeness: Literal["COMPLETE"] = "COMPLETE"
    page_count: int = Field(ge=0, le=10_000)
    element_count: int = Field(ge=1, le=1_000_000)
    paragraph_count: int = Field(ge=0, le=1_000_000)
    table_count: int = Field(ge=0, le=1_000_000)
    cell_count: int = Field(ge=0, le=1_000_000)
    canonical_size_bytes: int = Field(ge=1)
    output_checksum: Sha256
    created_at: datetime
    correlation_id: UUID
    causation_id: UUID | None

    @field_validator("provider_modified_at", "created_at")
    @classmethod
    def aware(cls, value: datetime) -> datetime:
        return utc(value)

    @model_validator(mode="after")
    def format_matches_mime(self) -> DocumentVersionV1:
        expected = {
            "application/pdf": "PDF",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
            "text/plain": "TXT",
        }[self.mime_type]
        if self.validated_format != expected:
            raise ValueError("validated format does not match MIME")
        if self.validated_format == "PDF" and self.page_count < 1:
            raise ValueError("PDF requires at least one page")
        return self


class DocumentElementV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["DOCUMENT_ELEMENT"] = "DOCUMENT_ELEMENT"
    document_version_id: Sha256
    element_id: Sha256
    kind: Literal["TEXT_BLOCK", "HEADING", "PARAGRAPH", "TABLE", "TABLE_ROW", "TABLE_CELL"]
    parent_element_id: Sha256 | None
    reading_order: int = Field(ge=1, le=1_000_000)
    format_ordinal: int = Field(ge=1, le=1_000_000)
    text: str | None = Field(max_length=8 * 1024 * 1024)
    citation: CitationLocatorV1
    element_checksum: Sha256
    canonicalization_version: Literal["L2-M03-CANONICAL-JSON-V1"] = "L2-M03-CANONICAL-JSON-V1"

    @model_validator(mode="after")
    def bindings_match(self) -> DocumentElementV1:
        if self.citation.document_version_id != self.document_version_id:
            raise ValueError("citation document binding mismatch")
        if self.citation.element_id != self.element_id:
            raise ValueError("citation element binding mismatch")
        if self.kind in {"TEXT_BLOCK", "HEADING", "PARAGRAPH", "TABLE_CELL"} and self.text is None:
            raise ValueError("text-bearing element requires text")
        return self


__all__ = ["DocumentElementV1", "DocumentVersionV1", "ParserProvenanceV1"]
