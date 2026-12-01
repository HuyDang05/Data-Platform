"""Immutable normalized record and document artifact contracts."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import Completeness, NormalizationInputBindingV1, PolicyBindingV1
from .values import NormalizedFieldV1


class DocumentElementKind(StrEnum):
    TEXT_BLOCK = "TEXT_BLOCK"
    HEADING = "HEADING"
    PARAGRAPH = "PARAGRAPH"
    TABLE = "TABLE"
    TABLE_ROW = "TABLE_ROW"
    CELL = "CELL"


class NormalizedDocumentElementV1(StrictContract):
    document_element_id: UUID
    source_document_element_id: Sha256 | None = None
    element_kind: DocumentElementKind
    reading_order: int = Field(ge=1)
    citation_locator_id: UUID
    source_citation_locator_id: Sha256 | None = None
    extracted_text_checksum: Sha256 | None = None
    parent_element_id: UUID | None = None
    table_row: int | None = Field(default=None, ge=0)
    table_column: int | None = Field(default=None, ge=0)
    fields: tuple[NormalizedFieldV1, ...] = Field(min_length=1)
    element_checksum: Sha256

    @model_validator(mode="after")
    def cell_position(self) -> "NormalizedDocumentElementV1":
        coordinates = (self.table_row, self.table_column)
        if self.element_kind == DocumentElementKind.CELL and None in coordinates:
            raise ValueError("cell requires row and column")
        if self.element_kind != DocumentElementKind.CELL and any(
            v is not None for v in coordinates
        ):
            raise ValueError("only cells carry row and column")
        return self


class ReviewReasonV1(StrictContract):
    """One specific, machine-readable reason why an output needs review.

    ``code`` is an ``ObservationCode`` value or a duplicate classification
    (``DUPLICATE_REPLAY``: identical later copy of ``related_*``;
    ``DUPLICATE_KEY_CONFLICT``: same duplicate key, different content).
    """

    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,63}$")
    canonical_path: str | None = Field(default=None, max_length=512)
    source_path: str | None = Field(default=None, max_length=1024)
    expected_type: str | None = Field(default=None, max_length=64)
    related_source_record_id: Sha256 | None = None
    related_source_id: str | None = Field(default=None, max_length=512)


class NormalizedOutputBaseV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_run_id: UUID
    output_id: Sha256
    output_version: int = Field(ge=1)
    input_binding: NormalizationInputBindingV1
    policy_binding: PolicyBindingV1
    completeness: Completeness
    fields: tuple[NormalizedFieldV1, ...] = Field(min_length=1)
    lineage_root: Sha256
    observation_root: Sha256
    predecessor_output_id: Sha256 | None = None
    created_at: datetime
    output_checksum: Sha256
    #: Specific reasons behind ``REVIEW_REQUIRED``.  Omitted from serialization
    #: when empty so outputs sealed before this field existed keep their bytes.
    review_reasons: tuple[ReviewReasonV1, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @field_validator("created_at")
    @classmethod
    def created_at_is_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        return value.astimezone(UTC)


class NormalizedRecordV1(NormalizedOutputBaseV1):
    message_type: Literal["NORMALIZED_RECORD"] = "NORMALIZED_RECORD"
    source_record_id: Sha256
    duplicate_group_ids: tuple[Sha256, ...] = ()
    rejected: bool = False
    rejection_codes: tuple[str, ...] = ()


class NormalizedArtifactV1(NormalizedOutputBaseV1):
    message_type: Literal["NORMALIZED_ARTIFACT"] = "NORMALIZED_ARTIFACT"
    document_version_id: Sha256
    elements: tuple[NormalizedDocumentElementV1, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def reading_order_is_stable(self) -> "NormalizedArtifactV1":
        orders = [item.reading_order for item in self.elements]
        if orders != sorted(orders) or len(orders) != len(set(orders)):
            raise ValueError("document elements require unique ordered reading positions")
        by_id = {item.document_element_id: item for item in self.elements}
        if len(by_id) != len(self.elements):
            raise ValueError("document element identities must be unique")
        for item in self.elements:
            if item.parent_element_id is None:
                if item.element_kind in {
                    DocumentElementKind.CELL,
                    DocumentElementKind.TABLE_ROW,
                }:
                    raise ValueError("table row/cell requires a table hierarchy parent")
                continue
            parent = by_id.get(item.parent_element_id)
            if parent is None:
                raise ValueError("document element parent must exist in the artifact")
            if item.element_kind == DocumentElementKind.CELL:
                if parent.element_kind not in {
                    DocumentElementKind.TABLE,
                    DocumentElementKind.TABLE_ROW,
                }:
                    raise ValueError("cell parent must be a table or table row")
            elif item.element_kind == DocumentElementKind.TABLE_ROW:
                if parent.element_kind != DocumentElementKind.TABLE:
                    raise ValueError("table row parent must be a table")
            elif parent.reading_order >= item.reading_order:
                raise ValueError("document parent must precede its child")
        return self


NormalizedOutputV1 = NormalizedRecordV1 | NormalizedArtifactV1

__all__ = [
    "DocumentElementKind",
    "NormalizedArtifactV1",
    "NormalizedDocumentElementV1",
    "NormalizedOutputV1",
    "NormalizedRecordV1",
    "ReviewReasonV1",
]
