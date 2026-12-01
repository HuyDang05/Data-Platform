from dataclasses import dataclass
from enum import StrEnum


class Capability(StrEnum):
    NOT_CONFIGURED = "NOT_CONFIGURED"
    NOT_MIGRATED = "NOT_MIGRATED"
    WAITING_FOR_DEPENDENCY = "WAITING_FOR_DEPENDENCY"
    DEGRADED = "DEGRADED"
    AVAILABLE = "AVAILABLE"


@dataclass(frozen=True, slots=True)
class OperationalStatus:
    capability: Capability
    queue_depth: int = 0
    retryable_jobs: int = 0
    integrity_failures: int = 0
    publish_to_receipt_lag_ms: int | None = None
    publish_to_current_lag_ms: int | None = None

    def __post_init__(self) -> None:
        values = (
            self.queue_depth,
            self.retryable_jobs,
            self.integrity_failures,
            self.publish_to_receipt_lag_ms or 0,
            self.publish_to_current_lag_ms or 0,
        )
        if any(value < 0 for value in values):
            raise ValueError("NEGATIVE_OPERATIONAL_METRIC")


__all__ = ["Capability", "OperationalStatus"]
