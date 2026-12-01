"""Framework-free closed field/value invariants."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from re import fullmatch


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


@dataclass(frozen=True, slots=True)
class Classification:
    level: str
    binding_ref: str

    def __post_init__(self) -> None:
        if self.level not in {"PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"}:
            raise ValueError("unknown classification")
        if not self.binding_ref:
            raise ValueError("classification binding is required")


@dataclass(frozen=True, slots=True)
class NormalizedValue:
    kind: ValueKind
    value: str | bool | None = None
    currency: str | None = None
    unit: str | None = None
    items: tuple[NormalizedValue, ...] | None = None
    entries: tuple[tuple[str, NormalizedValue], ...] | None = None

    def __post_init__(self) -> None:
        if self.kind is ValueKind.ARRAY:
            if self.items is None or any(
                item is not None for item in (self.value, self.currency, self.unit, self.entries)
            ):
                raise ValueError("ARRAY requires only items")
        elif self.kind is ValueKind.OBJECT:
            if self.entries is None or any(
                item is not None for item in (self.value, self.currency, self.unit, self.items)
            ):
                raise ValueError("OBJECT requires only entries")
            keys = [key for key, _ in self.entries]
            if len(keys) != len(set(keys)) or any(not key for key in keys):
                raise ValueError("OBJECT keys must be non-empty and unique")
        elif self.kind is ValueKind.MONEY:
            if not isinstance(self.value, str) or not self.currency:
                raise ValueError("MONEY requires decimal text and currency")
            if not fullmatch(r"[A-Z]{3}", self.currency):
                raise ValueError("currency must be ISO uppercase")
        elif self.kind is ValueKind.QUANTITY:
            if not isinstance(self.value, str) or not self.unit:
                raise ValueError("QUANTITY requires decimal text and unit")
        elif self.value is None or any(
            item is not None for item in (self.currency, self.unit, self.items, self.entries)
        ):
            raise ValueError("scalar normalized value has an invalid shape")


@dataclass(frozen=True, slots=True)
class CuratedField:
    state: FieldState
    value: NormalizedValue | None
    empty_subtype: EmptySubtype | None
    classification: Classification
    evidence_reference_ids: tuple[str, ...]
    field_checksum: str

    def __post_init__(self) -> None:
        if (self.state is FieldState.VALID) != (self.value is not None):
            raise ValueError("only VALID fields carry a value")
        if (self.state is FieldState.EMPTY) != (self.empty_subtype is not None):
            raise ValueError("only EMPTY fields carry an empty subtype")
        if not self.evidence_reference_ids or any(not item for item in self.evidence_reference_ids):
            raise ValueError("field evidence is required")
        if len(set(self.evidence_reference_ids)) != len(self.evidence_reference_ids):
            raise ValueError("field evidence must be unique")
        if not fullmatch(r"[0-9a-f]{64}", self.field_checksum):
            raise ValueError("field checksum must be sha256")

    def assert_typed_projection(self, projection: str | bool | None) -> None:
        expected = self.value.value if self.value is not None else None
        if projection != expected:
            raise ValueError("typed projection differs from the contracted field value")


__all__ = [
    "Classification",
    "CuratedField",
    "EmptySubtype",
    "FieldState",
    "NormalizedValue",
    "ValueKind",
]
