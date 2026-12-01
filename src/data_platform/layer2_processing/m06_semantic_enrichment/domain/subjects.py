"""Semantic subjects and explicit value-state invariants."""

from dataclasses import dataclass
from enum import StrEnum


class SubjectKind(StrEnum):
    CANONICAL_ENTITY = "CANONICAL_ENTITY"
    DOCUMENT = "DOCUMENT"
    DOCUMENT_MENTION = "DOCUMENT_MENTION"
    RECORD = "RECORD"


class ValueState(StrEnum):
    VALID = "VALID"
    MISSING = "MISSING"
    EXPLICIT_NULL = "EXPLICIT_NULL"
    EMPTY = "EMPTY"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"
    REDACTED = "REDACTED"
    CONFLICT = "CONFLICT"


@dataclass(frozen=True, slots=True)
class ExactSubject:
    organization_id: str
    kind: SubjectKind
    object_id: str
    version: int
    checksum: str

    def __post_init__(self) -> None:
        if not self.organization_id or not self.object_id:
            raise ValueError("subject organization and object identity are required")
        if self.version < 1 or len(self.checksum) != 64:
            raise ValueError("subject version/checksum is invalid")


@dataclass(frozen=True, slots=True)
class SemanticValue:
    state: ValueState
    protected_value_ref: str | None = None
    value_checksum: str | None = None
    derivation_formula: str | None = None

    def __post_init__(self) -> None:
        has_value = self.protected_value_ref is not None and self.value_checksum is not None
        if (self.state == ValueState.VALID) != has_value:
            raise ValueError("only VALID semantic values carry protected content")
        if (self.protected_value_ref is None) != (self.value_checksum is None):
            raise ValueError("value reference and checksum must be paired")
        if self.value_checksum is not None and len(self.value_checksum) != 64:
            raise ValueError("value checksum must be SHA-256")


__all__ = ["ExactSubject", "SemanticValue", "SubjectKind", "ValueState"]
