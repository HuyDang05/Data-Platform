"""Owner-prefixed safe errors for graph retrieval."""

from __future__ import annotations

from enum import StrEnum


class ReasonCode(StrEnum):
    CAPABILITY_NOT_READY = "L4-M05-CAPABILITY-NOT-READY"
    FILTER_UNSUPPORTED = "L4-M05-FILTER-UNSUPPORTED"
    RELATION_PATH_UNSUPPORTED = "L4-M05-RELATION-PATH-UNSUPPORTED"
    VISIBILITY_MISMATCH = "L4-M05-VISIBILITY-MISMATCH"
    TENANT_MISMATCH = "L4-M05-TENANT-MISMATCH"
    INTEGRITY_MISMATCH = "L4-M05-INTEGRITY-MISMATCH"
    EDGE_EVIDENCE_GAP = "L4-M05-EDGE-EVIDENCE-GAP"
    CURSOR_INVALID = "L4-M05-CURSOR-INVALID"
    DEADLINE_EXCEEDED = "L4-M05-DEADLINE-EXCEEDED"
    BUDGET_EXHAUSTED = "L4-M05-BUDGET-EXHAUSTED"
    CANCELLED = "L4-M05-CANCELLED"
    ACCESS_DENIED = "L4-M05-ACCESS-DENIED"
    DEPENDENCY_UNAVAILABLE = "L4-M05-DEPENDENCY-UNAVAILABLE"


_SAFE_MESSAGES = {
    ReasonCode.CAPABILITY_NOT_READY: "graph retrieval capability is not ready",
    ReasonCode.FILTER_UNSUPPORTED: "required pre-traversal policy filter is unsupported",
    ReasonCode.RELATION_PATH_UNSUPPORTED: "requested relationship path is unsupported",
    ReasonCode.VISIBILITY_MISMATCH: "graph visibility does not match the accepted binding",
    ReasonCode.TENANT_MISMATCH: "graph response organization does not match the request",
    ReasonCode.INTEGRITY_MISMATCH: "graph response failed integrity validation",
    ReasonCode.EDGE_EVIDENCE_GAP: "relation evidence pointer is unavailable",
    ReasonCode.CURSOR_INVALID: "graph cursor is invalid for this context",
    ReasonCode.DEADLINE_EXCEEDED: "graph retrieval deadline was exceeded",
    ReasonCode.BUDGET_EXHAUSTED: "graph retrieval budget was exhausted",
    ReasonCode.CANCELLED: "graph retrieval was cancelled",
    ReasonCode.ACCESS_DENIED: "graph retrieval was denied",
    ReasonCode.DEPENDENCY_UNAVAILABLE: "graph retrieval dependency is unavailable",
}


class GraphRetrieverError(Exception):
    """Safe domain failure with an explicit retry classification."""

    def __init__(self, code: ReasonCode, *, retryable: bool = False) -> None:
        super().__init__(_SAFE_MESSAGES[code])
        self.code = code
        self.retryable = retryable
        self.safe_message = _SAFE_MESSAGES[code]


class IntegrityError(GraphRetrieverError):
    def __init__(self, code: ReasonCode = ReasonCode.INTEGRITY_MISMATCH) -> None:
        super().__init__(code)


class CapabilityError(GraphRetrieverError):
    pass


__all__ = ["CapabilityError", "GraphRetrieverError", "IntegrityError", "ReasonCode"]
