"""ClassificationRoute recommendation for F006. F005 does not approve or verify."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from data_platform.layer1.domain.confidence import (
    PROVISIONAL_MIN,
    REVIEW_MIN,
    has_valid_evidence,
)

ROUTE_BLOCKED = "BLOCKED"
ROUTE_PENDING_REVIEW = "PENDING_REVIEW"
ROUTE_NEEDS_MORE_CONTEXT = "NEEDS_MORE_CONTEXT"
ROUTE_PROVISIONAL = "PROVISIONAL_CANDIDATE"
ALLOWED_ROUTES = frozenset(
    {ROUTE_BLOCKED, ROUTE_PENDING_REVIEW, ROUTE_NEEDS_MORE_CONTEXT, ROUTE_PROVISIONAL}
)
_HIGH_RISK_PII = (
    "employee identifier",
    "government",
    "credential",
    "national id",
    "passport",
    "tax id",
)


@dataclass(frozen=True, slots=True)
class ClassificationRoute:
    recommendation: str
    reason_code: str


def _severity(item: object) -> str:
    if isinstance(item, Mapping):
        return str(item.get("severity") or "NONE")
    return str(getattr(item, "severity", "NONE"))


def _blocks_provisional(claims: Sequence[Mapping[str, object]]) -> bool:
    for claim in claims:
        if (
            str(claim.get("claim_type")) == "SENSITIVITY"
            and str(claim.get("proposed_value") or "").upper() == "RESTRICTED"
        ):
            return True
        if str(claim.get("claim_type")) != "PII":
            continue
        blob = " ".join(
            str(claim.get(key) or "") for key in ("proposed_value", "term_id", "explanation")
        ).casefold()
        if any(token in blob for token in _HIGH_RISK_PII):
            return True
    return False


def recommend_route(
    *,
    blocked: bool,
    blocked_reason: str | None = None,
    claims: Sequence[Mapping[str, object]],
    conflicts: Sequence[object] = (),
    evidence: Sequence[Mapping[str, object]] = (),
    already_expanded: bool = False,
) -> ClassificationRoute:
    if blocked:
        return ClassificationRoute(ROUTE_BLOCKED, blocked_reason or "SAFETY_CHECK_FAILED")
    if any(_severity(item) == "HIGH" for item in conflicts):
        return ClassificationRoute(ROUTE_PENDING_REVIEW, "HIGH_CONFLICT")
    if not claims:
        return ClassificationRoute(ROUTE_NEEDS_MORE_CONTEXT, "NO_RULE_EVIDENCE")
    weakest = min(float(item.get("confidence") or 0.0) for item in claims)
    if weakest < REVIEW_MIN:
        if already_expanded:
            return ClassificationRoute(ROUTE_PENDING_REVIEW, "STILL_BELOW_CONTEXT")
        return ClassificationRoute(ROUTE_NEEDS_MORE_CONTEXT, "BELOW_CONTEXT_THRESHOLD")
    if weakest < PROVISIONAL_MIN:
        return ClassificationRoute(ROUTE_PENDING_REVIEW, "BELOW_PROVISIONAL")
    if _blocks_provisional(claims):
        return ClassificationRoute(ROUTE_PENDING_REVIEW, "RESTRICTED_OR_HIGH_RISK_PII")
    if not all(has_valid_evidence(item.get("claim_id"), evidence) for item in claims):
        return ClassificationRoute(ROUTE_PENDING_REVIEW, "MISSING_EVIDENCE")
    return ClassificationRoute(ROUTE_PROVISIONAL, "PROVISIONAL_THRESHOLD")
