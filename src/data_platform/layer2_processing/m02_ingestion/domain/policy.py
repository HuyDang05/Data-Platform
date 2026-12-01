"""Immutable M02 ingestion policy."""

from dataclasses import dataclass

from .errors import BindingError, PayloadLimitError


@dataclass(frozen=True, slots=True)
class IngestionPolicy:
    version: str = "m02-atlas-v1"
    ordering_version: str = "MONGODB_ID_ASC_SIMPLE_V1"
    max_records: int = 500
    max_raw_bytes: int = 8 * 1024 * 1024
    max_envelope_bytes: int = 24 * 1024 * 1024
    max_batch_bytes: int = 32 * 1024 * 1024
    provider_timeout_seconds: int = 10
    max_drift_observations: int = 1000
    filter_digest: str = "EMPTY"
    projection_digest: str = "FULL_DOCUMENT"

    def __post_init__(self) -> None:
        if not 1 <= self.max_records <= 1000:
            raise PayloadLimitError()
        if not 1 <= self.max_raw_bytes <= 16 * 1024 * 1024:
            raise PayloadLimitError()
        if self.max_envelope_bytes > 24 * 1024 * 1024 or self.max_batch_bytes > 32 * 1024 * 1024:
            raise PayloadLimitError()
        if self.ordering_version != "MONGODB_ID_ASC_SIMPLE_V1":
            raise BindingError("L2-M02-ORDERING-UNSUPPORTED")
        if self.filter_digest != "EMPTY" or self.projection_digest != "FULL_DOCUMENT":
            raise BindingError("L2-M02-QUERY-POLICY-DENIED")


__all__ = ["IngestionPolicy"]
