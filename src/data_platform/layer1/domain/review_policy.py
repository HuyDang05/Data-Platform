"""Versioned review policy rules for routing type, priority, and approval count."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID

from data_platform.layer1.domain.review_task import (
    ReviewerRole,
    ReviewPriority,
    ReviewTask,
    ReviewType,
    create_review_task,
)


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
    if bool(payload["no_auto_approve"]) is False:
        raise ValueError("P1 review policy must keep no_auto_approve")
    policy = ReviewPolicy(
        policy_version=str(payload["policy_version"]),
        first_time_verification=bool(payload["first_time_verification"]),
        standard_required_approval_count=int(payload["standard_required_approval_count"]),
        restricted_required_approval_count=int(payload["restricted_required_approval_count"]),
        claim_required_before_decide=bool(payload.get("claim_required_before_decide", True)),
        default_sla_hours=int(payload["default_sla_hours"]),
        due_soon_hours=int(payload["due_soon_hours"]),
        unmapped_domain_queue=str(payload["unmapped_domain_queue"]),
        no_auto_approve=True,
    )
    assert_no_auto_approve(policy)
    return policy


def assert_no_auto_approve(policy: ReviewPolicy) -> None:
    if policy.no_auto_approve is False:
        raise ValueError("P1 review policy must keep no_auto_approve")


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


def fingerprint_evidence(links: Sequence[Mapping[str, object]]) -> str:
    joined = "|".join(sorted(str(item.get("evidence_id") or "") for item in links))
    return sha256(joined.encode("utf-8")).hexdigest()


def natural_review_idempotency_key(
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    input_fingerprint: str,
    policy_version: str,
    primary_reason_code: str,
) -> str:
    material = "|".join(
        (
            tenant_id,
            str(asset_id),
            str(asset_version),
            input_fingerprint,
            policy_version,
            primary_reason_code,
        )
    )
    return f"f006-{sha256(material.encode('utf-8')).hexdigest()}"


def domain_from_claims(claims: Sequence[Mapping[str, object]]) -> str | None:
    for claim in claims:
        if str(claim.get("claim_type") or "") != "DOMAIN":
            continue
        value = str(claim.get("proposed_value") or "").strip()
        if value:
            return value
    return None


def restricted_or_pii_from_claims(claims: Sequence[Mapping[str, object]]) -> bool:
    for claim in claims:
        claim_type = str(claim.get("claim_type") or "")
        proposed = str(claim.get("proposed_value") or "").upper()
        if claim_type == "SENSITIVITY" and proposed == "RESTRICTED":
            return True
        if claim_type == "PII":
            return True
    return False


def high_conflict_from_reports(reports: Sequence[Mapping[str, object]]) -> bool:
    return any(str(item.get("severity") or "") == "HIGH" for item in reports)


def required_role_for(review_type: ReviewType) -> ReviewerRole:
    if review_type is ReviewType.SECURITY_REVIEW:
        return ReviewerRole.SECURITY_REVIEWER
    return ReviewerRole.DATA_STEWARD


def build_review_task(
    *,
    policy: ReviewPolicy,
    plan: ReviewIntakePlan,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    proposal_id: UUID,
    classification_run_id: UUID,
    input_fingerprint: str,
    evidence_fingerprint: str,
    reason_codes: tuple[str, ...],
    correlation_id: UUID,
    idempotency_key: str,
    created_at: datetime,
    causation_id: UUID | None = None,
    task_id: UUID | None = None,
) -> ReviewTask:
    return create_review_task(
        tenant_id=tenant_id,
        asset_id=asset_id,
        asset_version=asset_version,
        proposal_id=proposal_id,
        classification_run_id=classification_run_id,
        input_fingerprint=input_fingerprint,
        evidence_fingerprint=evidence_fingerprint,
        review_type=plan.review_type,
        reason_codes=reason_codes,
        required_domain=plan.required_domain,
        required_role=required_role_for(plan.review_type),
        required_approval_count=plan.required_approval_count,
        priority=plan.priority,
        sla_due_at=created_at + timedelta(hours=policy.default_sla_hours),
        policy_version=policy.policy_version,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        created_at=created_at,
        causation_id=causation_id,
        task_id=task_id,
    )
