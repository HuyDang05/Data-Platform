"""Exact sealed normalization batch contracts for downstream consumers."""

from enum import StrEnum
from hashlib import sha256
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1

from ..v1.common import OutputKind
from ..v1.outputs import NormalizedOutputV1


class OutputKindCountV2(StrictContract):
    output_kind: OutputKind
    count: int = Field(ge=0)


class ChunkingStructuralRole(StrEnum):
    DOCUMENT_ROOT = "DOCUMENT_ROOT"
    HEADING = "HEADING"
    PARAGRAPH = "PARAGRAPH"
    LIST_ITEM = "LIST_ITEM"
    TABLE_ROW = "TABLE_ROW"
    CODE_BLOCK = "CODE_BLOCK"
    JSON_BLOCK = "JSON_BLOCK"
    RECORD_FIELD = "RECORD_FIELD"


class ChunkingSourceGranularity(StrEnum):
    FIELD = "FIELD"
    ELEMENT = "ELEMENT"
    SPAN = "SPAN"
    CELL = "CELL"


class NormalizedChunkingElementV2(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    normalized_output_ref: ExactRefV1
    element_id: str = Field(min_length=1, max_length=128)
    ordered_index: int = Field(ge=0)
    structural_role: ChunkingStructuralRole
    section_path: tuple[str, ...] = Field(default=(), max_length=32)
    normalized_text_ref: str = Field(min_length=1, max_length=1024)
    normalized_text_checksum: Sha256
    evidence_ref: ExactRefV1
    source_granularity: ChunkingSourceGranularity
    access_policy_ref: ExactRefV1
    sensitivity: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
    #: The exact normalized text the reference names, delivered inline to the
    #: authorized M07 consumer.  When present it must hash to the checksum.
    normalized_text: str | None = Field(default=None, max_length=200_000)
    #: Stable Layer 1 asset identity of the source document (all versions).
    source_asset_id: str | None = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def exact_tenant(self) -> Self:
        refs = (self.normalized_output_ref, self.evidence_ref, self.access_policy_ref)
        if any(ref.organization_id != self.organization_id for ref in refs):
            raise ValueError("chunking element references must belong to the same organization")
        if (
            self.normalized_text is not None
            and sha256(self.normalized_text.encode("utf-8")).hexdigest()
            != self.normalized_text_checksum
        ):
            raise ValueError("normalized text does not match its checksum")
        return self


class NormalizationBatchReferenceV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["NORMALIZATION_BATCH_REFERENCE"] = "NORMALIZATION_BATCH_REFERENCE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    state: Literal["SEALED"] = "SEALED"
    output_count: int = Field(ge=0)
    counts: tuple[OutputKindCountV2, ...]
    root_checksum: Sha256
    terminal_checkpoint: ExactRefV1

    @model_validator(mode="after")
    def exact_counts_and_owner(self) -> Self:
        kinds = [item.output_kind for item in self.counts]
        if len(set(kinds)) != len(kinds):
            raise ValueError("output kind counts must be unique")
        if sum(item.count for item in self.counts) != self.output_count:
            raise ValueError("output kind counts must equal output_count")
        if (
            self.terminal_checkpoint.owner != "L2-M04"
            or self.terminal_checkpoint.organization_id != self.organization_id
        ):
            raise ValueError("terminal checkpoint must be an exact M04 reference")
        return self


class FieldClassificationBindingV2(StrictContract):
    """Additive M01 projection data without changing sealed V1 output bytes."""

    canonical_path: str = Field(min_length=1, max_length=512)
    classification: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
    classification_binding_ref: ExactRefV1
    evidence_refs: tuple[ExactRefV1, ...] = Field(min_length=1, max_length=32)
    field_checksum: Sha256


class DocumentLocatorBindingV2(StrictContract):
    document_element_id: UUID
    source_asset_id: str = Field(min_length=1, max_length=128)
    citation_locator_ref: ExactRefV1
    reading_order: int = Field(ge=1)


class CuratedOutputBindingV2(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    output_id: Sha256
    output_version: int = Field(ge=1)
    output_checksum: Sha256
    batch_id: UUID
    batch_version: int = Field(ge=1)
    batch_root_checksum: Sha256
    source_asset_id: str = Field(min_length=1, max_length=128)
    field_classifications: tuple[FieldClassificationBindingV2, ...] = ()
    document_locators: tuple[DocumentLocatorBindingV2, ...] = ()

    @model_validator(mode="after")
    def references_share_tenant(self) -> Self:
        refs = tuple(
            ref
            for field in self.field_classifications
            for ref in (field.classification_binding_ref, *field.evidence_refs)
        ) + tuple(locator.citation_locator_ref for locator in self.document_locators)
        if any(ref.organization_id != self.organization_id for ref in refs):
            raise ValueError("curated output binding references must share an organization")
        return self


class NormalizationBatchPageV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["NORMALIZATION_BATCH_PAGE"] = "NORMALIZATION_BATCH_PAGE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256
    page_number: int = Field(ge=1)
    outputs: tuple[NormalizedOutputV1, ...] = Field(max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)
    page_checksum: Sha256
    chunking_elements: tuple[NormalizedChunkingElementV2, ...] = Field(default=(), max_length=500)
    curated_bindings: tuple[CuratedOutputBindingV2, ...] = Field(default=(), max_length=500)


__all__ = [
    "ChunkingSourceGranularity",
    "ChunkingStructuralRole",
    "CuratedOutputBindingV2",
    "DocumentLocatorBindingV2",
    "FieldClassificationBindingV2",
    "NormalizationBatchPageV2",
    "NormalizationBatchReferenceV2",
    "NormalizedChunkingElementV2",
    "OutputKindCountV2",
]
