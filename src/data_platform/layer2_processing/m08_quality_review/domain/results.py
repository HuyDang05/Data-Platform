"""Immutable quality rule results and applicability semantics."""

from dataclasses import dataclass
from enum import StrEnum

from .rules import QualityRule


class RuleStatus(StrEnum):
    PASS = "PASS"  # noqa: S105 - rule outcome, not a credential
    WARN = "WARN"
    FAIL = "FAIL"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    ERROR = "ERROR"


@dataclass(frozen=True, slots=True)
class RuleResult:
    result_id: str
    target_id: str
    rule: QualityRule
    status: RuleStatus
    score_bp: int | None = None
    expected_count: int | None = None
    valid_count: int | None = None
    applicability_proof: str | None = None
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.status == RuleStatus.NOT_APPLICABLE and not self.applicability_proof:
            raise ValueError("NOT_APPLICABLE requires proof")
        if self.status == RuleStatus.ERROR and self.score_bp is not None:
            raise ValueError("ERROR cannot carry successful score")
        if self.score_bp is not None and not 0 <= self.score_bp <= 10000:
            raise ValueError("score out of range")
        if self.expected_count is not None and self.expected_count < 0:
            raise ValueError("negative denominator")


__all__ = ["RuleResult", "RuleStatus"]
