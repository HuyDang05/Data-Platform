"""Technical validation and compatibility contracts."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .common import AdapterPinV1, StrictContract
from .errors import NormalizedAdapterErrorV1


class Availability(StrEnum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNSUPPORTED = "UNSUPPORTED"


class ValidationOutcome(StrEnum):
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ValidationOperation(StrEnum):
    VALIDATE_CONFIG = "VALIDATE_CONFIG"
    VALIDATE_CONNECTION = "VALIDATE_CONNECTION"


class ValidationFactV1(StrictContract):
    name: str = Field(min_length=1)
    status: Availability
    detail: str | None = None


class TechnicalValidationV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    adapter_pin: AdapterPinV1
    source_id: UUID
    config_version_id: UUID
    operation: ValidationOperation
    outcome: ValidationOutcome
    facts: tuple[ValidationFactV1, ...]
    error: NormalizedAdapterErrorV1 | None

    @model_validator(mode="after")
    def validate_error(self) -> "TechnicalValidationV1":
        if (self.outcome is ValidationOutcome.SUCCEEDED) != (self.error is None):
            raise ValueError("success forbids an error; failure/cancellation requires one")
        return self
