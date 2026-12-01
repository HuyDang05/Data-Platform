"""Framework-free M07 domain failures and safe reason codes."""

from dataclasses import dataclass
from enum import StrEnum


class ReasonCode(StrEnum):
    POLICY_CONTEXT_UNUSABLE = "L4-M07-POLICY-CONTEXT-UNUSABLE"
    INTEGRITY_REJECTED = "L4-M07-INTEGRITY-REJECTED"
    REQUIRED_DEPENDENCY_BLOCKED = "L4-M07-REQUIRED-DEPENDENCY-BLOCKED"
    DEADLINE_EXCEEDED = "L4-M07-DEADLINE-EXCEEDED"
    CAPABILITY_NOT_READY = "L4-M07-CAPABILITY-NOT-READY"
    EDGE_EVIDENCE_MISSING = "L4-M07-EDGE-EVIDENCE-MISSING"
    LINEAGE_INCOMPLETE = "L4-M07-LINEAGE-INCOMPLETE"
    OPTIONAL_DEPENDENCY_DEGRADED = "L4-M07-OPTIONAL-DEPENDENCY-DEGRADED"


@dataclass(frozen=True, slots=True)
class CompositionError(Exception):
    code: ReasonCode
    owner_category: str = "L4_M07"
    retryable: bool = False

    def __str__(self) -> str:
        return self.code.value


__all__ = ["CompositionError", "ReasonCode"]
