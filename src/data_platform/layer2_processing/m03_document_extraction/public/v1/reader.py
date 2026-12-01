"""Complete-only public document extraction reader."""

from __future__ import annotations

from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1

from .documents import DocumentElementV1, DocumentVersionV1


class DocumentExtractionBatchReferenceV1(StrictContract):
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
    artifact: ImmutableArtifactReferenceV1
    document_version_id: Sha256
    completeness: Literal["COMPLETE"] = "COMPLETE"
    element_count: int = Field(ge=1, le=1_000_000)
    page_count: int = Field(ge=0, le=10_000)
    table_count: int = Field(ge=0, le=1_000_000)
    cell_count: int = Field(ge=0, le=1_000_000)
    canonical_size_bytes: int = Field(ge=1)
    output_checksum: Sha256
    root_checksum: Sha256
    terminal_checkpoint_reference_id: UUID

    @model_validator(mode="after")
    def artifact_is_extraction(self) -> DocumentExtractionBatchReferenceV1:
        if self.artifact.artifact_kind != "DOCUMENT_EXTRACTION_BATCH":
            raise ValueError("wrong artifact kind")
        if self.artifact.artifact_version != 1:
            raise ValueError("wrong artifact version")
        if self.artifact.checksum_sha256 != self.root_checksum:
            raise ValueError("artifact/root checksum mismatch")
        return self


class DocumentExtractionBatchReadRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M04"] = "L2-M04"
    artifact_id: UUID
    artifact_version: Literal[1] = 1
    artifact_checksum: Sha256
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    asset_id: str = Field(min_length=1, max_length=128)
    document_version_id: Sha256
    cursor: str | None = Field(default=None, max_length=4096)
    max_elements: int = Field(default=500, ge=1, le=500)
    max_canonical_bytes: int = Field(default=8 * 1024 * 1024, ge=1, le=8 * 1024 * 1024)


class DocumentExtractionBatchResolveRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M04"] = "L2-M04"
    artifact: ImmutableArtifactReferenceV1


class DocumentExtractionPageV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["DOCUMENT_EXTRACTION_PAGE"] = "DOCUMENT_EXTRACTION_PAGE"
    organization_id: str = Field(min_length=1, max_length=64)
    artifact_id: UUID
    artifact_version: Literal[1] = 1
    artifact_checksum: Sha256
    document_version_id: Sha256
    document: DocumentVersionV1
    complete_document: Literal[True] = True
    page_sequence: int = Field(ge=1)
    elements: tuple[DocumentElementV1, ...] = Field(min_length=1, max_length=500)
    canonical_size_bytes: int = Field(ge=1, le=8 * 1024 * 1024)
    next_cursor: str | None = Field(default=None, max_length=4096)
    page_checksum: Sha256

    @model_validator(mode="after")
    def document_bindings_match(self) -> DocumentExtractionPageV1:
        if self.document.document_version_id != self.document_version_id:
            raise ValueError("document version mismatch")
        if self.document.organization_id != self.organization_id:
            raise ValueError("organization mismatch")
        if any(item.document_version_id != self.document_version_id for item in self.elements):
            raise ValueError("element document binding mismatch")
        orders = [item.reading_order for item in self.elements]
        if orders != sorted(orders) or len(orders) != len(set(orders)):
            raise ValueError("elements must have unique ordered reading positions")
        return self


class DocumentExtractionBatchReaderV1(Protocol):
    def read_page(
        self, request: DocumentExtractionBatchReadRequestV1
    ) -> DocumentExtractionPageV1: ...


class DocumentExtractionBatchReferenceResolverV1(Protocol):
    def resolve_reference(
        self, request: DocumentExtractionBatchResolveRequestV1
    ) -> DocumentExtractionBatchReferenceV1: ...


__all__ = [
    "DocumentExtractionBatchReadRequestV1",
    "DocumentExtractionBatchReaderV1",
    "DocumentExtractionBatchReferenceResolverV1",
    "DocumentExtractionBatchReferenceV1",
    "DocumentExtractionBatchResolveRequestV1",
    "DocumentExtractionPageV1",
]
