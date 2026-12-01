"""Framework-free error taxonomy for L3-M03."""

from dataclasses import dataclass
from enum import StrEnum


class GraphErrorCode(StrEnum):
    INTEGRITY_CONFLICT = "INTEGRITY_CONFLICT"
    ENDPOINT_MISSING = "ENDPOINT_MISSING"
    ENDPOINT_TYPE_MISMATCH = "ENDPOINT_TYPE_MISMATCH"
    RELATION_NOT_ALLOWED = "RELATION_NOT_ALLOWED"
    MAPPING_UNKNOWN = "MAPPING_UNKNOWN"
    MAPPING_DISABLED = "MAPPING_DISABLED"
    UNAUTHORIZED = "UNAUTHORIZED"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    WAITING_FOR_L3_M04 = "WAITING_FOR_L3_M04"
    GRAPH_UNAVAILABLE = "GRAPH_UNAVAILABLE"
    VISIBILITY_LAG = "VISIBILITY_LAG"
    STALE_PROJECTION = "STALE_PROJECTION"
    RECEIPT_MISMATCH = "RECEIPT_MISMATCH"
    INVALID_CURSOR = "INVALID_CURSOR"
    BOUNDS_EXCEEDED = "BOUNDS_EXCEEDED"


@dataclass(frozen=True, slots=True)
class GraphDomainError(ValueError):
    code: GraphErrorCode
    safe_message: str
    retryable: bool = False

    def __str__(self) -> str:
        return self.safe_message


__all__ = ["GraphDomainError", "GraphErrorCode"]
