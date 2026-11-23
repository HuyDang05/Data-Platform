"""PRE policy decisions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .filters import intersect_grants
from .grants import GrantSet, Obligation
from .policies import Policy
from .values import Decision


@dataclass(frozen=True, slots=True)
class PreDecision:
    decision: Decision
    reason_code: str
    grants: GrantSet = field(default_factory=GrantSet)
    obligations: tuple[Obligation, ...] = ()


def decide_pre(
    *, organization_id: str, purpose: str, requested: GrantSet, policy: Policy, now: datetime
) -> PreDecision:
    if organization_id != policy.organization_id:
        return PreDecision(Decision.DENY, "ORGANIZATION_CONCEALED")
    if not policy.is_eligible(now):
        return PreDecision(Decision.DENY, "POLICY_INELIGIBLE")
    if purpose not in policy.purposes:
        return PreDecision(Decision.DENY, "PURPOSE_DENIED")
    grants = intersect_grants(requested, policy.grants)
    if requested.scopes and not grants.scopes:
        return PreDecision(Decision.DENY, "SCOPE_DENIED")
    masking = any(item.kind in {"MASK", "DROP"} for item in policy.obligations)
    decision = Decision.ALLOW_WITH_MASKING if masking else Decision.ALLOW
    return PreDecision(decision, "POLICY_ALLOW", grants, policy.obligations)
