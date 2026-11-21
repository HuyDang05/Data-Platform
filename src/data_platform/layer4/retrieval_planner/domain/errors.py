"""Framework-free planner errors and stable safe codes."""

from dataclasses import dataclass
from enum import StrEnum


class ReasonCode(StrEnum):
    PLANNED = "L4-M02-PLANNED"
    QUERY_AMBIGUOUS = "L4-M02-QUERY-AMBIGUOUS"
    UNSUPPORTED_CAPABILITY = "L4-M02-UNSUPPORTED-CAPABILITY"
    UNSUPPORTED_RELATION_PATH = "L4-M02-UNSUPPORTED-RELATION-PATH"
    PROFILE_MISMATCH = "L4-M02-PROFILE-MISMATCH"
    FILTER_UNSUPPORTED = "L4-M02-FILTER-UNSUPPORTED"
    POLICY_CONTEXT_UNUSABLE = "L4-M02-POLICY-CONTEXT-UNUSABLE"
    SNAPSHOT_UNUSABLE = "L4-M02-SNAPSHOT-UNUSABLE"
    BUDGET_UNSATISFIABLE = "L4-M02-BUDGET-UNSATISFIABLE"
    CONTRACT_UNSUPPORTED = "L4-M02-CONTRACT-UNSUPPORTED"
    AUTO_DENSE_OMITTED = "L4-M02-AUTO-DENSE-OMITTED"


@dataclass(frozen=True, slots=True)
class PlannerError(Exception):
    code: ReasonCode
    safe_detail: str
    owner_category: str = "L4_M02"
    retryability: str = "NOT_RETRYABLE"

    def __str__(self) -> str:
        return f"{self.code}: {self.safe_detail}"


__all__ = ["PlannerError", "ReasonCode"]
