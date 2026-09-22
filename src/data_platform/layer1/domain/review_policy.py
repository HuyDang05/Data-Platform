"""Versioned review policy rules for routing type, priority, and approval count."""

from __future__ import annotations

from dataclasses import dataclass

from data_platform.layer1.domain.review_task import ReviewPriority, ReviewType


@dataclass(frozen=True, slots=True)
class ReviewPolicy:
    policy_version: str
    first_time_verification: bool
    standard_required_approval_count: int
    restricted_required_approval_count: int
    claim_required_before_decide: bool
    default_sla_hours: int
    due_soon_hours: int
    unmapped_domain_queue: str
    no_auto_approve: bool


@dataclass(frozen=True, slots=True)
class ReviewIntakePlan:
    review_type: ReviewType
    priority: ReviewPriority
    required_approval_count: int
    required_domain: str | None
    create_task: bool


def load_review_policy(payload: dict[str, object]) -> ReviewPolicy:
    return ReviewPolicy(
        policy_version=str(payload["policy_version"]),
        first_time_verification=bool(payload["first_time_verification"]),
        standard_required_approval_count=int(payload["standard_required_approval_count"]),
        restricted_required_approval_count=int(payload["restricted_required_approval_count"]),
        claim_required_before_decide=bool(payload.get("claim_required_before_decide", True)),
        default_sla_hours=int(payload["default_sla_hours"]),
        due_soon_hours=int(payload["due_soon_hours"]),
        unmapped_domain_queue=str(payload["unmapped_domain_queue"]),
        no_auto_approve=bool(payload["no_auto_approve"]),
    )


def plan_review_intake(
    policy: ReviewPolicy,
    *,
    recommendation: str,
    reason_code: str,
    high_conflict: bool = False,
    restricted_or_pii: bool = False,
    first_time: bool = False,
    known_domain: str | None = None,
) -> ReviewIntakePlan:
    if policy.no_auto_approve is False:
        raise ValueError("P1 review policy must keep no_auto_approve")
    create = (
        recommendation in {"PENDING_REVIEW", "NEEDS_MORE_CONTEXT", "BLOCKED"}
        or (first_time and policy.first_time_verification)
        or high_conflict
        or restricted_or_pii
    )
    if high_conflict:
        review_type = ReviewType.CONFLICT_REVIEW
        priority = ReviewPriority.HIGH
    elif restricted_or_pii or recommendation == "BLOCKED":
        review_type = (
            ReviewType.SECURITY_REVIEW
            if reason_code.startswith("SAFETY")
            else ReviewType.SENSITIVITY_PII_REVIEW
        )
        priority = ReviewPriority.CRITICAL
    elif reason_code == "STALE_VERIFIED":
        review_type = ReviewType.STALE_REVERIFICATION
        priority = ReviewPriority.HIGH
    else:
        review_type = ReviewType.SEMANTIC_REVIEW
        priority = ReviewPriority.NORMAL
    domain = known_domain or policy.unmapped_domain_queue
    count = (
        policy.restricted_required_approval_count
        if restricted_or_pii
        else policy.standard_required_approval_count
    )
    return ReviewIntakePlan(
        review_type=review_type,
        priority=priority,
        required_approval_count=count,
        required_domain=domain,
        create_task=bool(create),
    )
