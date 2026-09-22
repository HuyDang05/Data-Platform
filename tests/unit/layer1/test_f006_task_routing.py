"""US1 routing-to-task: PENDING_REVIEW, first-time, conflict, Restricted, default queue."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from data_platform.layer1.domain.review_policy import (
    build_review_task,
    fingerprint_evidence,
    load_review_policy,
    natural_review_idempotency_key,
    plan_review_intake,
)
from data_platform.layer1.domain.review_task import ReviewerRole, ReviewPriority, ReviewType

NOW = datetime(2026, 9, 22, tzinfo=UTC)


def _policy() -> object:
    return load_review_policy(
        {
            "policy_version": "review-policy-f006-v1",
            "first_time_verification": True,
            "standard_required_approval_count": 1,
            "restricted_required_approval_count": 1,
            "claim_required_before_decide": True,
            "default_sla_hours": 48,
            "due_soon_hours": 4,
            "unmapped_domain_queue": "GOVERNANCE_DEFAULT",
            "no_auto_approve": True,
        }
    )


def test_pending_review_creates_semantic_task_with_fingerprints() -> None:
    policy = _policy()
    plan = plan_review_intake(
        policy,
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain="HR",
    )
    task = build_review_task(
        policy=policy,
        plan=plan,
        tenant_id="synthetic-tenant",
        asset_id=uuid4(),
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=uuid4(),
        idempotency_key="f006-ingest-0001",
        created_at=NOW,
    )
    assert plan.create_task is True
    assert task.review_type is ReviewType.SEMANTIC_REVIEW
    assert task.priority is ReviewPriority.NORMAL
    assert task.required_domain == "HR"
    assert task.input_fingerprint == "a" * 64
    assert task.evidence_fingerprint == "b" * 64
    assert task.sla_due_at == NOW + timedelta(hours=48)
    assert task.required_role is ReviewerRole.DATA_STEWARD
    assert task.claimed_by is None


def test_first_time_provisional_still_creates_review_task() -> None:
    plan = plan_review_intake(
        _policy(),
        recommendation="PROVISIONAL_CANDIDATE",
        reason_code="PROVISIONAL_THRESHOLD",
        first_time=True,
        known_domain="HR",
    )
    assert plan.create_task is True
    assert plan.review_type is ReviewType.SEMANTIC_REVIEW


def test_high_conflict_is_conflict_review_high() -> None:
    plan = plan_review_intake(
        _policy(),
        recommendation="PENDING_REVIEW",
        reason_code="HIGH_CONFLICT",
        high_conflict=True,
        known_domain="Finance",
    )
    assert plan.review_type is ReviewType.CONFLICT_REVIEW
    assert plan.priority is ReviewPriority.HIGH
    assert plan.create_task is True


def test_restricted_or_pii_is_sensitivity_critical() -> None:
    plan = plan_review_intake(
        _policy(),
        recommendation="PENDING_REVIEW",
        reason_code="RESTRICTED_OR_HIGH_RISK_PII",
        restricted_or_pii=True,
        known_domain="HR",
    )
    assert plan.review_type is ReviewType.SENSITIVITY_PII_REVIEW
    assert plan.priority is ReviewPriority.CRITICAL


def test_safety_blocked_is_security_review() -> None:
    plan = plan_review_intake(
        _policy(),
        recommendation="BLOCKED",
        reason_code="SAFETY_CHECK_FAILED",
        restricted_or_pii=True,
    )
    assert plan.review_type is ReviewType.SECURITY_REVIEW
    assert plan.priority is ReviewPriority.CRITICAL


def test_unmapped_domain_uses_governance_default_queue() -> None:
    plan = plan_review_intake(
        _policy(),
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain=None,
    )
    assert plan.required_domain == "GOVERNANCE_DEFAULT"


def test_duplicate_fingerprint_uses_same_natural_idempotency_key() -> None:
    asset_id = uuid4()
    first = natural_review_idempotency_key(
        tenant_id="synthetic-tenant",
        asset_id=asset_id,
        asset_version=1,
        input_fingerprint="c" * 64,
        policy_version="review-policy-f006-v1",
        primary_reason_code="BELOW_PROVISIONAL",
    )
    second = natural_review_idempotency_key(
        tenant_id="synthetic-tenant",
        asset_id=asset_id,
        asset_version=1,
        input_fingerprint="c" * 64,
        policy_version="review-policy-f006-v1",
        primary_reason_code="BELOW_PROVISIONAL",
    )
    assert first == second
    assert first.startswith("f006-")
    assert len(first) <= 128
    assert fingerprint_evidence(
        ({"evidence_id": "ev-2"}, {"evidence_id": "ev-1"})
    ) == fingerprint_evidence(({"evidence_id": "ev-1"}, {"evidence_id": "ev-2"}))
