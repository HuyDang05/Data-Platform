"""Non-disclosing execution and read authorization guards."""

from datetime import datetime

from data_platform.layer2_processing.m04_cleaning_normalization.domain.errors import (
    NormalizationError,
)


def require_execution(
    *,
    target_module: str,
    operation: str,
    lease_expires_at: datetime,
    deadline_at: datetime,
    now: datetime,
) -> None:
    if target_module != "L2-M04" or operation != "NORMALIZE_DATA":
        raise NormalizationError("L2-M04-UNSUPPORTED-COMMAND")
    if lease_expires_at <= now or deadline_at <= now:
        raise NormalizationError("L2-M04-DEADLINE-EXPIRED", "NON_RETRYABLE")


def require_organization(expected: str, observed: str) -> None:
    if not expected or expected != observed:
        raise NormalizationError("L2-M04-NOT-FOUND", "NON_RETRYABLE")


__all__ = ["require_execution", "require_organization"]
