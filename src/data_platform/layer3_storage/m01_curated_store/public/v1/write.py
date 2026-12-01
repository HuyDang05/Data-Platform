"""Draft CuratedWritePortV1 DTOs and protocol."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Protocol

from pydantic import Field, JsonValue, model_validator

from .common import (
    ClassificationV1,
    NonEmptyString,
    OrganizationId,
    ReferenceId,
    ReferenceValidationReceiptV1,
    SafeErrorV1,
    Sha256,
    StrictContract,
)


class NormalizedValueV1(StrictContract):
    kind: Literal[
        "TEXT",
        "BOOLEAN",
        "INTEGER",
        "DECIMAL",
        "DATE",
        "LOCAL_TIME",
        "LOCAL_DATETIME",
        "OFFSET_DATETIME",
        "INSTANT",
        "DURATION",
        "EMAIL",
        "PHONE",
        "CUSTOMER_CODE",
        "MONEY",
        "QUANTITY",
        "ENUM",
        "ARRAY",
        "OBJECT",
    ]
    value: str | bool | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    unit: str | None = Field(default=None, min_length=1, max_length=64)
    items: tuple[NormalizedValueV1, ...] | None = Field(default=None, max_length=500)
    entries: dict[str, NormalizedValueV1] | None = None

    @model_validator(mode="after")
    def validate_shape(self) -> NormalizedValueV1:
        if self.entries is not None and len(self.entries) > 500:
            raise ValueError("entries exceeds 500")
        if self.kind == "ARRAY" and self.items is None:
            raise ValueError("ARRAY requires items")
        if self.kind == "OBJECT" and self.entries is None:
            raise ValueError("OBJECT requires entries")
        if self.kind == "MONEY" and (self.value is None or self.currency is None):
            raise ValueError("MONEY requires value and currency")
        if self.kind == "QUANTITY" and (self.value is None or self.unit is None):
            raise ValueError("QUANTITY requires value and unit")
        if self.kind not in {"ARRAY", "OBJECT"} and self.value is None:
            raise ValueError(f"{self.kind} requires value")
        return self


class _FieldBaseV1(StrictContract):
    classification: ClassificationV1
    evidence_reference_ids: tuple[ReferenceId, ...] = Field(min_length=1)
    field_checksum: Sha256


class ValidFieldV1(_FieldBaseV1):
    state: Literal["VALID"] = "VALID"
    value: NormalizedValueV1


class EmptyFieldV1(_FieldBaseV1):
    state: Literal["EMPTY"] = "EMPTY"
    empty_subtype: Literal["ZERO_LENGTH", "WHITESPACE_ONLY", "EMPTY_COLLECTION", "EMPTY_OBJECT"]


class NonValueFieldV1(_FieldBaseV1):
    state: Literal["MISSING", "EXPLICIT_NULL", "UNKNOWN", "INVALID", "REDACTED"]


type FieldStateV1 = Annotated[
    ValidFieldV1 | EmptyFieldV1 | NonValueFieldV1, Field(discriminator="state")
]


class _BaseItemV1(StrictContract):
    item_type: str
    row_key: NonEmptyString
    item_version: int = Field(ge=1)
    item_checksum: Sha256
    classification: ClassificationV1
    evidence_reference_ids: tuple[ReferenceId, ...] = Field(min_length=1)
    source_reference_ids: tuple[ReferenceId, ...] = Field(min_length=1)
    source_asset_id: NonEmptyString | None = None


class CuratedRecordV1(_BaseItemV1):
    item_type: Literal["CURATED_RECORD"] = "CURATED_RECORD"
    collection: NonEmptyString
    business_key: NonEmptyString | None = None
    source_record_reference: ReferenceId
    event_at: datetime | None = None
    fields: dict[str, FieldStateV1] = Field(min_length=1)


class DocumentElementV1(_BaseItemV1):
    item_type: Literal["DOCUMENT_ELEMENT"] = "DOCUMENT_ELEMENT"
    document_id: NonEmptyString
    element_id: NonEmptyString
    parent_element_id: NonEmptyString | None = None
    reading_order: int = Field(ge=1)
    role: NonEmptyString
    heading_path: tuple[NonEmptyString, ...] = Field(default=(), max_length=32)
    page_number: int | None = Field(default=None, ge=1)
    text: str = Field(max_length=200_000)
    text_checksum: Sha256
    citation_locator: dict[str, str | int | float | bool | None] = Field(min_length=1)


class CanonicalEntityV1(_BaseItemV1):
    item_type: Literal["CANONICAL_ENTITY"] = "CANONICAL_ENTITY"
    entity_id: NonEmptyString
    entity_type: Literal["CUSTOMER", "ORDER", "TICKET_COMPLAINT", "DOCUMENT", "DOCUMENT_MENTION"]
    entity_version: int = Field(ge=1)
    snapshot_id: Sha256 | None = None
    snapshot_checksum: Sha256
    predecessor_snapshot_id: Sha256 | None = None
    attributes: dict[str, FieldStateV1] = Field(default_factory=dict)


class EntityMemberV1(_BaseItemV1):
    item_type: Literal["ENTITY_MEMBER"] = "ENTITY_MEMBER"
    entity_id: NonEmptyString
    member_id: NonEmptyString
    member_version_id: NonEmptyString
    normalized_output_reference: ReferenceId
    decision_id: NonEmptyString
    membership_state: Literal["ACTIVE", "SUPERSEDED"]
    confidence_bp: int = Field(ge=0, le=10_000)


class EntityRelationV1(_BaseItemV1):
    item_type: Literal["ENTITY_RELATION"] = "ENTITY_RELATION"
    relation_id: NonEmptyString
    subject_id: NonEmptyString
    predicate: NonEmptyString
    object_id: NonEmptyString
    confidence_bp: int = Field(ge=0, le=10_000)


class SemanticFactV1(_BaseItemV1):
    item_type: Literal["SEMANTIC_FACT"] = "SEMANTIC_FACT"
    fact_id: NonEmptyString
    fact_key: NonEmptyString
    value: JsonValue
    subject_ids: tuple[NonEmptyString, ...] = Field(min_length=1)
    processors: tuple[Literal["RULE", "MODEL"], ...] = Field(min_length=1)
    confidence_bp: int = Field(ge=0, le=10_000)
    disposition: Literal["ACCEPTED"] = "ACCEPTED"
    acceptance_basis: Literal["MACHINE", "HUMAN_REVIEWED"]
    review_receipt_reference: ReferenceId | None = None


type CuratedItemV1 = Annotated[
    CuratedRecordV1
    | DocumentElementV1
    | CanonicalEntityV1
    | EntityMemberV1
    | EntityRelationV1
    | SemanticFactV1,
    Field(discriminator="item_type"),
]


class MemberOutputRefV1(StrictContract):
    """The exact M04 output behind one entity member of the page (lookup index input only).

    Carried beside the items, never inside them: the item root of an entity page stays exactly
    what earlier writes committed.
    """

    member_version_id: NonEmptyString
    entity_id: NonEmptyString
    entity_type: Literal["CUSTOMER", "ORDER", "TICKET_COMPLAINT", "DOCUMENT_MENTION"]
    output_checksum: Sha256


class CuratedWriteRequestV1(StrictContract):
    contract: Literal["data-platform.l3.m01.curated-write.v1"] = (
        "data-platform.l3.m01.curated-write.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["WRITE_CURATED_PAGE"] = "WRITE_CURATED_PAGE"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    scope_key: NonEmptyString
    group_kind: Literal[
        "NORMALIZED_RECORDS", "NORMALIZED_TEXT", "ENTITY_RESOLUTION", "SEMANTIC_ARTIFACTS"
    ]
    artifact_id: NonEmptyString
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    producer_module: Literal["L2-M04", "L2-M05", "L2-M06"]
    page_key: NonEmptyString
    page_number: int | None = Field(default=None, ge=1)
    page_checksum: Sha256
    root_profile: Literal["L3-M01-CURATED-ROOT-1"] = "L3-M01-CURATED-ROOT-1"
    expected_item_count: int = Field(ge=1, le=500)
    idempotency_key: str = Field(min_length=16, max_length=512)
    reference_validation_receipt: ReferenceValidationReceiptV1
    items: tuple[CuratedItemV1, ...] = Field(min_length=1, max_length=500)
    member_output_refs: tuple[MemberOutputRefV1, ...] = Field(default=(), max_length=500)

    @model_validator(mode="after")
    def count_matches(self) -> CuratedWriteRequestV1:
        if self.expected_item_count != len(self.items):
            raise ValueError("expected_item_count must equal items length")
        members = {
            (item.member_version_id, item.entity_id)
            for item in self.items
            if isinstance(item, EntityMemberV1)
        }
        if any(
            (ref.member_version_id, ref.entity_id) not in members for ref in self.member_output_refs
        ):
            raise ValueError("member_output_refs must describe entity members of this page")
        return self


class CuratedWriteErrorV1(SafeErrorV1):
    code: Literal[
        "L3-M01-INTEGRITY-CONFLICT",
        "L3-M01-TENANT-MISMATCH",
        "L3-M01-REFERENCE-GAP",
        "L3-M01-CLASSIFICATION-GAP",
        "L3-M01-SCHEMA-CONFLICT",
        "L3-M01-RETRYABLE-STORE",
    ]


class CuratedWriteResultV1(StrictContract):
    contract: Literal["data-platform.l3.m01.curated-write-result.v1"] = (
        "data-platform.l3.m01.curated-write-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["CURATED_PAGE_WRITE_RESULT"] = "CURATED_PAGE_WRITE_RESULT"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    artifact_id: NonEmptyString
    artifact_version: int = Field(ge=1)
    page_key: NonEmptyString
    status: Literal["COMMITTED", "UNCHANGED", "FAILED"]
    accepted_count: int = Field(ge=0, le=500)
    inserted_count: int = Field(ge=0, le=500)
    unchanged_count: int = Field(ge=0, le=500)
    rejected_count: int = Field(ge=0, le=500)
    item_root: Sha256
    page_checksum: Sha256
    root_profile: Literal["L3-M01-CURATED-ROOT-1"] = "L3-M01-CURATED-ROOT-1"
    next_cursor: str | None = Field(default=None, max_length=4096)
    error: CuratedWriteErrorV1 | None = None
    committed_at: datetime


class CuratedWritePortV1(Protocol):
    def write(self, request: CuratedWriteRequestV1) -> CuratedWriteResultV1: ...


__all__ = [name for name in globals() if name.endswith("V1") and not name.startswith("_")]
