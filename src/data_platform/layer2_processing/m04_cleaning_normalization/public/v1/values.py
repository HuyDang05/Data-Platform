"""Closed field states and canonical typed values."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1


class FieldState(StrEnum):
    VALID = "VALID"
    MISSING = "MISSING"
    EXPLICIT_NULL = "EXPLICIT_NULL"
    EMPTY = "EMPTY"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"
    REDACTED = "REDACTED"


class EmptySubtype(StrEnum):
    ZERO_LENGTH = "ZERO_LENGTH"
    WHITESPACE_ONLY = "WHITESPACE_ONLY"
    EMPTY_COLLECTION = "EMPTY_COLLECTION"
    EMPTY_OBJECT = "EMPTY_OBJECT"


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
    MONEY = "MONEY"
    QUANTITY = "QUANTITY"
    ENUM = "ENUM"
    ARRAY = "ARRAY"
    OBJECT = "OBJECT"


class NormalizedValueV1(StrictContract):
    kind: ValueKind
    value: str | bool | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    unit: str | None = Field(default=None, min_length=1, max_length=64)
    items: tuple["NormalizedValueV1", ...] | None = None
    entries: tuple[tuple[str, "NormalizedValueV1"], ...] | None = None

    @model_validator(mode="after")
    def shape_matches_kind(self) -> "NormalizedValueV1":
        if self.kind == ValueKind.ARRAY:
            if self.items is None or any(
                x is not None for x in (self.value, self.currency, self.unit, self.entries)
            ):
                raise ValueError("array value has an invalid shape")
        elif self.kind == ValueKind.OBJECT:
            if self.entries is None or any(
                x is not None for x in (self.value, self.currency, self.unit, self.items)
            ):
                raise ValueError("object value has an invalid shape")
        elif self.kind == ValueKind.MONEY:
            if not isinstance(self.value, str) or self.currency is None:
                raise ValueError("money requires decimal text and currency")
        elif self.kind == ValueKind.QUANTITY:
            if not isinstance(self.value, str) or self.unit is None:
                raise ValueError("quantity requires decimal text and unit")
        elif self.value is None or any(
            x is not None for x in (self.currency, self.unit, self.items, self.entries)
        ):
            raise ValueError("scalar value has an invalid shape")
        if self.kind in {ValueKind.INTEGER, ValueKind.DECIMAL, ValueKind.MONEY, ValueKind.QUANTITY}:
            text = str(self.value)
            if "e" in text.lower() or text in {"NaN", "Infinity", "-Infinity"}:
                raise ValueError("numeric values must be finite non-exponent strings")
        return self


class RawEvidenceReferenceV1(StrictContract):
    upstream_artifact: ImmutableArtifactReferenceV1
    source_identity: str = Field(min_length=1, max_length=512)
    source_path: str = Field(min_length=1, max_length=1024)
    raw_value_checksum: Sha256 | None = None
    document_element_id: UUID | None = None
    citation_locator_id: UUID | None = None
    content_reference: str | None = Field(default=None, max_length=512)


class NormalizedFieldV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    field_id: Sha256
    canonical_path: str = Field(min_length=1, max_length=512)
    state: FieldState
    value: NormalizedValueV1 | None = None
    empty_subtype: EmptySubtype | None = None
    evidence: tuple[RawEvidenceReferenceV1, ...] = Field(min_length=1)
    mapping_rule_id: str | None = Field(default=None, max_length=128)
    transformation_reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    event_ids: tuple[Sha256, ...] = ()
    observation_ids: tuple[Sha256, ...] = ()
    contributor_field_ids: tuple[Sha256, ...] = ()
    field_checksum: Sha256

    @model_validator(mode="after")
    def state_value_contract(self) -> "NormalizedFieldV1":
        if self.state == FieldState.VALID and self.value is None:
            raise ValueError("VALID requires a normalized value")
        if self.state != FieldState.VALID and self.value is not None:
            raise ValueError("non-valid states cannot carry normalized values")
        if self.state == FieldState.EMPTY and self.empty_subtype is None:
            raise ValueError("EMPTY requires an empty subtype")
        if self.state != FieldState.EMPTY and self.empty_subtype is not None:
            raise ValueError("only EMPTY can carry an empty subtype")
        if self.mapping_rule_id is None and not self.contributor_field_ids:
            raise ValueError("field requires a mapping rule or derived contributors")
        return self


__all__ = [
    "EmptySubtype",
    "FieldState",
    "NormalizedFieldV1",
    "NormalizedValueV1",
    "RawEvidenceReferenceV1",
    "ValueKind",
]
