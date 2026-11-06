"""Quality report gate and adjudication policy."""

from dataclasses import dataclass
from enum import StrEnum

from .errors import QualityTechnicalError
from .results import RuleResult, RuleStatus
from .rules import WaiverPolicy


class GateDecision(StrEnum):
    PASS = "PASS"  # noqa: S105 - quality outcome, not a credential
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    FAIL = "FAIL"


@dataclass(frozen=True, slots=True)
class GateOutcome:
    decision: GateDecision
    reasons: tuple[str, ...]


def decide_gate(
    *,
    results: tuple[RuleResult, ...],
    content_score_bp: int,
    mandatory_review: bool = False,
    producer_accepted: bool = True,
    pending_owner_effects: bool = False,
) -> GateOutcome:
    if any(item.status == RuleStatus.ERROR for item in results):
        raise QualityTechnicalError("technical rule error")
    unwaivable = [
        item
        for item in results
        if item.status == RuleStatus.FAIL
        and item.rule.blocking
        and item.rule.waiver_policy == WaiverPolicy.NEVER
    ]
    if unwaivable:
        return GateOutcome(GateDecision.FAIL, ("UNWAIVABLE_BLOCKING_FAILURE",))
    if content_score_bp < 8000:
        return GateOutcome(GateDecision.FAIL, ("QUALITY_SCORE_BELOW_8000",))
    if mandatory_review or 8000 <= content_score_bp < 9500:
        return GateOutcome(GateDecision.REVIEW_REQUIRED, ("REVIEW_REQUIRED",))
    if not producer_accepted or pending_owner_effects:
        return GateOutcome(GateDecision.REVIEW_REQUIRED, ("PREREQUISITE_PENDING",))
    return GateOutcome(GateDecision.PASS, ("QUALITY_PASS",))


def can_adjudicate(result: RuleResult) -> bool:
    return result.rule.waiver_policy == WaiverPolicy.AUTHORIZED_REVIEW and bool(
        result.evidence_refs
    )


__all__ = ["GateDecision", "GateOutcome", "can_adjudicate", "decide_gate"]
