"""Lossless typed evidence-hit values returned by the structured retriever."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Any

from .values import ArtifactReference, Classification, ItemIdentity


class FieldState(StrEnum):
    VALID = "VALID"
    MISSING = "MISSING"
    EXPLICIT_NULL = "EXPLICIT_NULL"
    EMPTY = "EMPTY"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"
    REDACTED = "REDACTED"


class ValueKind(StrEnum):
    TEXT = "TEXT"
    BOOLEAN = "BOOLEAN"
    INTEGER = "INTEGER"
    DECIMAL = "DECIMAL"
    DATE = "DATE"
    LOCAL_TIME = "LOCAL_TIME"
    LOCAL_DATETIME = "LOCAL_DATETIME"
    OFFSET_DATETIME = "OFFSET_DATETIME"
    INSTANT = "INSTANT"
    DURATION = "DURATION"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    CUSTOMER_CODE = "CUSTOMER_CODE"
    ENUM = "ENUM"
    MONEY = "MONEY"
    QUANTITY = "QUANTITY"
    ARRAY = "ARRAY"
    OBJECT = "OBJECT"


@dataclass(frozen=True, slots=True)
class NormalizedValue:
    kind: ValueKind | str
    value: Any = None
    currency: str | None = None
    unit: str | None = None
    precision: int | None = None
    items: tuple[NormalizedValue, ...] = ()
    entries: Mapping[str, NormalizedValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        kind = ValueKind(self.kind)
        object.__setattr__(self, "kind", kind)
        entries = dict(self.entries)
        if len(self.items) > 100 or len(entries) > 100:
            raise ValueError("recursive normalized value exceeds bounds")
        if kind is ValueKind.MONEY and (self.value is None or not self.currency):
            raise ValueError("money requires value and currency")
        if kind is ValueKind.QUANTITY and (self.value is None or not self.unit):
            raise ValueError("quantity requires value and unit")
        if kind is ValueKind.ARRAY:
            if self.value is not None or entries:
                raise ValueError("array can carry only items")
        elif kind is ValueKind.OBJECT:
            if self.value is not None or self.items:
                raise ValueError("object can carry only entries")
        elif self.value is None:
            raise ValueError("scalar normalized value requires a value")
        if kind not in {ValueKind.MONEY} and self.currency is not None:
            raise ValueError("currency applies only to money")
        if kind not in {ValueKind.QUANTITY} and self.unit is not None:
            raise ValueError("unit applies only to quantity")
        if (
            kind
            not in {
                ValueKind.DECIMAL,
                ValueKind.DATE,
                ValueKind.LOCAL_TIME,
                ValueKind.LOCAL_DATETIME,
                ValueKind.OFFSET_DATETIME,
                ValueKind.INSTANT,
            }
            and self.precision is not None
        ):
            raise ValueError("precision is invalid for this value kind")
        object.__setattr__(self, "entries", MappingProxyType(entries))


@dataclass(frozen=True, slots=True)
class FieldValue:
    state: FieldState
    value: NormalizedValue | None = None
    empty_subtype: str | None = None
    safe_reason: str | None = None
    classification: Classification | None = None
    evidence_reference_ids: tuple[str, ...] = ()
    field_checksum: str | None = None

    def __post_init__(self) -> None:
        if self.state is FieldState.VALID and self.value is None:
            raise ValueError("VALID field requires a normalized value")
        if self.state is not FieldState.VALID and self.value is not None:
            raise ValueError("non-value field state cannot carry a value")
        if self.state is FieldState.EMPTY and not self.empty_subtype:
            raise ValueError("EMPTY field requires an empty subtype")
        if self.state is not FieldState.EMPTY and self.empty_subtype is not None:
            raise ValueError("empty subtype applies only to EMPTY")


class LineageState(StrEnum):
    VERIFIED = "VERIFIED"
    UNVERIFIED_REFERENCE = "UNVERIFIED_REFERENCE"


@dataclass(frozen=True, slots=True)
class CuratedRecord:
    collection: str
    source_record_reference: str
    fields: Mapping[str, FieldValue]
    business_key: str | None = None
    event_at: str | None = None

    def __post_init__(self) -> None:
        if not self.collection or not self.source_record_reference:
            raise ValueError("record identity is incomplete")
        object.__setattr__(self, "fields", MappingProxyType(dict(self.fields)))


@dataclass(frozen=True, slots=True)
class DocumentElement:
    document_id: str
    element_id: str
    reading_order: int
    role: str
    text_checksum: str
    citation_locator: Mapping[str, Any]
    parent_element_id: str | None = None
    heading_path: tuple[str, ...] = ()
    page_number: int | None = None
    text: str = ""

    def __post_init__(self) -> None:
        if not all((self.document_id, self.element_id, self.role, self.text_checksum)):
            raise ValueError("document element identity is incomplete")
        if self.reading_order < 1 or (self.page_number is not None and self.page_number < 1):
            raise ValueError("document position is invalid")
        object.__setattr__(self, "citation_locator", MappingProxyType(dict(self.citation_locator)))


@dataclass(frozen=True, slots=True)
class CanonicalEntity:
    entity_id: str
    entity_type: str
    entity_version: int
    attributes: Mapping[str, FieldValue]

    def __post_init__(self) -> None:
        if not self.entity_id or self.entity_version < 1:
            raise ValueError("canonical entity identity is invalid")
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))


@dataclass(frozen=True, slots=True)
class EntityMember:
    entity_id: str
    member_id: str
    member_version_id: str
    membership_state: str
    decision_id: str | None = None
    confidence_bp: int | None = None

    def __post_init__(self) -> None:
        if not all((self.entity_id, self.member_id, self.member_version_id)):
            raise ValueError("member identity is incomplete")
        if self.membership_state not in {"ACTIVE", "SUPERSEDED"}:
            raise ValueError("membership state is invalid")
        if self.confidence_bp is not None and not 0 <= self.confidence_bp <= 10_000:
            raise ValueError("member confidence basis points are invalid")


@dataclass(frozen=True, slots=True)
class EntityRelation:
    relation_id: str
    subject_id: str
    predicate: str
    object_id: str
    requested_direction: str | None = None

    def __post_init__(self) -> None:
        if not all((self.relation_id, self.subject_id, self.predicate, self.object_id)):
            raise ValueError("relation endpoints are incomplete")
        if self.requested_direction not in {None, "OUTBOUND", "INBOUND", "BOTH"}:
            raise ValueError("requested relation direction is invalid")


@dataclass(frozen=True, slots=True)
class SemanticFact:
    fact_id: str
    fact_key: str
    subject_ids: tuple[str, ...]
    acceptance_basis: str
    disposition: str = "ACCEPTED"
    value: Any = None

    def __post_init__(self) -> None:
        if not self.fact_id or not self.fact_key or not self.subject_ids:
            raise ValueError("fact identity is incomplete")
        if self.disposition != "ACCEPTED":
            raise ValueError("only accepted facts are retrievable")
        if self.acceptance_basis not in {"MACHINE", "HUMAN_REVIEWED"}:
            raise ValueError("fact acceptance basis is invalid")


StructuredPayload = (
    CuratedRecord | DocumentElement | CanonicalEntity | EntityMember | EntityRelation | SemanticFact
)


@dataclass(frozen=True, slots=True)
class StructuredHit:
    identity: ItemIdentity
    organization_id: str
    scope_key: str
    classification: Classification
    fields: Mapping[str, FieldValue]
    payload: StructuredPayload | None = None
    artifact: ArtifactReference | None = None
    membership_id: str | None = None
    lineage_state: LineageState = LineageState.VERIFIED
    locator: str | None = None
    evidence_reference_ids: tuple[str, ...] = ()
    source_reference_ids: tuple[str, ...] = ()
    #: Lossless public projection built by the producer adapter (opaque to the domain).
    public: Any = None

    def __post_init__(self) -> None:
        if not self.organization_id or not self.scope_key:
            raise ValueError("structured hit identity is incomplete")
        if self.lineage_state is LineageState.UNVERIFIED_REFERENCE and self.locator is None:
            raise ValueError("unverified reference requires a locator")
        object.__setattr__(self, "fields", MappingProxyType(dict(self.fields)))


__all__ = [
    "CanonicalEntity",
    "CuratedRecord",
    "DocumentElement",
    "EntityMember",
    "EntityRelation",
    "FieldState",
    "FieldValue",
    "LineageState",
    "NormalizedValue",
    "SemanticFact",
    "StructuredHit",
    "ValueKind",
]
