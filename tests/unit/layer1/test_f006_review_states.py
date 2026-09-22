"""ReviewTask status transitions, claim-before-decide, and no auto-approve."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from data_platform.layer1.domain.review_policy import load_review_policy, plan_review_intake
from data_platform.layer1.domain.review_states import (
    AssignmentStatus,
    ReviewTaskStatus,
    apply_transition,
    bump_version,
    can_transition,
    forbid_auto_approve,
    is_decidable,
    is_terminal,
)
from data_platform.layer1.domain.review_task import (
    ReviewerRole,
    ReviewPriority,
    ReviewTask,
    ReviewType,
    create_review_task,
)


def _now() -> datetime:
    return datetime(2026, 9, 22, tzinfo=UTC)


def _task(**overrides: object) -> ReviewTask:
    values: dict[str, object] = {
        "tenant_id": "local-demo",
        "asset_id": uuid4(),
        "asset_version": 1,
        "proposal_id": uuid4(),
        "classification_run_id": uuid4(),
        "input_fingerprint": "a" * 64,
        "evidence_fingerprint": "b" * 64,
        "review_type": ReviewType.SEMANTIC_REVIEW,
        "reason_codes": ("PENDING_REVIEW",),
        "required_domain": "HR",
        "required_role": ReviewerRole.DATA_STEWARD,
        "required_approval_count": 1,
        "priority": ReviewPriority.NORMAL,
        "sla_due_at": _now() + timedelta(hours=48),
        "policy_version": "review-policy-f006-v1",
        "correlation_id": uuid4(),
        "idempotency_key": "f006-ingest-0001",
        "created_at": _now(),
    }
    values.update(overrides)
    return create_review_task(**values)  # type: ignore[arg-type]


def test_create_task_starts_pending_version_one() -> None:
    task = _task()
    assert task.status is ReviewTaskStatus.PENDING
    assert task.version == 1
    assert task.etag() == 1
    assert task.assignment_status is AssignmentStatus.UNASSIGNED
    assert task.decidable() is False
    assert task.terminal() is False


def test_claim_then_approve_is_legal_and_reassigned_is_not_a_task_status() -> None:
    assert can_transition(ReviewTaskStatus.PENDING, ReviewTaskStatus.CLAIMED)
    assert apply_transition(ReviewTaskStatus.CLAIMED, ReviewTaskStatus.APPROVED) is (
        ReviewTaskStatus.APPROVED
    )
    assert "REASSIGNED" not in {item.value for item in ReviewTaskStatus}
    assert AssignmentStatus.REASSIGNED.value == "REASSIGNED"
    assert is_terminal(ReviewTaskStatus.APPROVED)
    assert is_decidable(ReviewTaskStatus.CLAIMED)
    assert not is_decidable(ReviewTaskStatus.PENDING)


def test_claim_before_decide_and_illegal_transition() -> None:
    task = _task()
    with pytest.raises(ValueError, match="CLAIMED"):
        task.require_claimed_for_decision()
    with pytest.raises(ValueError, match="illegal review transition"):
        apply_transition(ReviewTaskStatus.PENDING, ReviewTaskStatus.APPROVED)


def test_version_bump_and_no_auto_approve() -> None:
    assert bump_version(3) == 4
    with pytest.raises(ValueError, match="auto-approve"):
        forbid_auto_approve()


def test_policy_maps_high_conflict_and_keeps_approval_count_one() -> None:
    policy = load_review_policy(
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
    plan = plan_review_intake(
        policy,
        recommendation="PENDING_REVIEW",
        reason_code="HIGH_CONFLICT",
        high_conflict=True,
        known_domain=None,
    )
    assert plan.review_type is ReviewType.CONFLICT_REVIEW
    assert plan.priority is ReviewPriority.HIGH
    assert plan.required_domain == "GOVERNANCE_DEFAULT"
    assert plan.required_approval_count == 1
    assert plan.create_task is True
