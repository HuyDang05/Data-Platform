"""Safe validation and drift observations."""

from enum import StrEnum
from typing import Literal

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


class ObservationCode(StrEnum):
    FIELD_ADDED = "FIELD_ADDED"
    FIELD_REMOVED = "FIELD_REMOVED"
    TYPE_CHANGED = "TYPE_CHANGED"
    MIXED_SHAPE = "MIXED_SHAPE"
    UNMAPPED_FIELD = "UNMAPPED_FIELD"
    UNMAPPED_ENUM = "UNMAPPED_ENUM"
    LOCALE_AMBIGUOUS = "LOCALE_AMBIGUOUS"
    TIMEZONE_MISSING = "TIMEZONE_MISSING"
    CURRENCY_AMBIGUOUS = "CURRENCY_AMBIGUOUS"
    UNIT_UNKNOWN = "UNIT_UNKNOWN"
    INVALID_FORMAT = "INVALID_FORMAT"
    DUPLICATE_CANDIDATE = "DUPLICATE_CANDIDATE"
    REQUIRED_FIELD_MISSING = "REQUIRED_FIELD_MISSING"
    NULL_NOT_ALLOWED = "NULL_NOT_ALLOWED"
    PHONE_REGION_MISSING = "PHONE_REGION_MISSING"
    UNIT_INCOMPATIBLE = "UNIT_INCOMPATIBLE"
    REDACTED_FIELD = "REDACTED_FIELD"
    BOUND_EXCEEDED = "BOUND_EXCEEDED"
    CANONICAL_CONSTRAINT_VIOLATION = "CANONICAL_CONSTRAINT_VIOLATION"
    POLICY_MISMATCH = "POLICY_MISMATCH"


class ObservationSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class ValidationObservationV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["VALIDATION_OBSERVATION"] = "VALIDATION_OBSERVATION"
    observation_id: Sha256
    code: ObservationCode
    severity: ObservationSeverity
    review_required: bool
    source_path: str = Field(min_length=1, max_length=1024)
    expected_type: str | None = Field(default=None, max_length=64)
    observed_type: str | None = Field(default=None, max_length=64)
    affected_count: int = Field(default=1, ge=1)
    evidence_checksum: Sha256
    observation_checksum: Sha256


__all__ = ["ObservationCode", "ObservationSeverity", "ValidationObservationV1"]
