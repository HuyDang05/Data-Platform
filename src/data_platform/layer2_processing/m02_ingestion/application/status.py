"""Safe M02 outcome classification helpers."""

from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    IngestionError,
)


def status_state(error: IngestionError) -> str:
    return {
        "RETRYABLE": "RETRYABLE_FAILED",
        "NON_RETRYABLE": "NON_RETRYABLE_FAILED",
        "QUARANTINED": "QUARANTINED",
        "REFERENCE_INACTIVE": "REFERENCE_REVOKED",
    }[error.classification]


__all__ = ["status_state"]
