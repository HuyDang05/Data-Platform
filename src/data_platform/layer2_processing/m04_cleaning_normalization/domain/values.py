"""Source-state classification without imputation."""

from dataclasses import dataclass

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    EmptySubtype,
    FieldState,
)


@dataclass(frozen=True, slots=True)
class ClassifiedValue:
    state: FieldState
    raw: object | None
    empty_subtype: EmptySubtype | None = None
    reason_code: str = "SOURCE_VALUE"


def classify(
    *,
    present: bool,
    raw: object | None,
    unknown_tokens: frozenset[str] = frozenset(),
    redacted_tokens: frozenset[str] = frozenset(),
) -> ClassifiedValue:
    if not present:
        return ClassifiedValue(FieldState.MISSING, None, reason_code="SOURCE_MISSING")
    if raw is None:
        return ClassifiedValue(FieldState.EXPLICIT_NULL, None, reason_code="SOURCE_NULL")
    if isinstance(raw, str):
        if raw in redacted_tokens:
            return ClassifiedValue(FieldState.REDACTED, raw, reason_code="SOURCE_REDACTED")
        if raw in unknown_tokens:
            return ClassifiedValue(FieldState.UNKNOWN, raw, reason_code="SOURCE_UNKNOWN")
        if raw == "":
            return ClassifiedValue(FieldState.EMPTY, raw, EmptySubtype.ZERO_LENGTH, "SOURCE_EMPTY")
        if raw.isspace():
            return ClassifiedValue(
                FieldState.EMPTY, raw, EmptySubtype.WHITESPACE_ONLY, "SOURCE_WHITESPACE_EMPTY"
            )
    if raw == []:
        return ClassifiedValue(FieldState.EMPTY, raw, EmptySubtype.EMPTY_COLLECTION, "SOURCE_EMPTY")
    if raw == {}:
        return ClassifiedValue(FieldState.EMPTY, raw, EmptySubtype.EMPTY_OBJECT, "SOURCE_EMPTY")
    return ClassifiedValue(FieldState.VALID, raw)


__all__ = ["ClassifiedValue", "classify"]
