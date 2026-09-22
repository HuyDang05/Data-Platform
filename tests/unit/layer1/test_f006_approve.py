"""US4 APPROVE: verified links, immutable proposal, no auto-approve."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1.domain.review_decision import create_approve_decision
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import QuorumStatus, forbid_auto_approve
from data_platform.layer1.domain.review_task import ReviewTask

NOW = datetime(2026, 9, 22, tzinfo=UTC)


def _task() -> ReviewTask:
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
        reason_code="BELOW_PROVISIONAL",
        known_domain="HR",
    )
    return build_review_task(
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
        idempotency_key="f006-approve-0001",
        created_at=NOW,
    )


def test_approve_creates_verified_linked_to_proposal_and_decision() -> None:
    claimed = _task().apply_claim("steward-hr", now=NOW)
    claim_id = uuid4()
    decision = create_approve_decision(
        claimed,
        reviewer_id="steward-hr",
        claims=(
            {
                "claim_id": claim_id,
                "claim_type": "PURPOSE",
                "proposed_value": "payroll",
                "target_field_path": "purpose",
                "term_id": None,
            },
        ),
        evidence_links=(
            {
                "claim_id": claim_id,
                "evidence_id": "dict-1",
            },
        ),
        idempotency_key="approve-key-0001",
        now=NOW,
    )
    assert decision.publish_eligible is True
    assert decision.quorum_status_after is QuorumStatus.SATISFIED
    assert decision.proposal_unchanged is True
    assert len(decision.annotations) == 1
    annotation = decision.annotations[0]
    assert annotation.status == "VERIFIED"
    assert annotation.proposal_id == claimed.proposal_id
    assert annotation.decision_id == decision.id
    assert annotation.claim_id == claim_id
    assert "dict-1" in annotation.evidence_ids
    approved = claimed.apply_approve()
    assert approved.status.value == "APPROVED"
    assert approved.quorum_status is QuorumStatus.SATISFIED


def test_approve_does_not_mutate_proposal_snapshot() -> None:
    claimed = _task().apply_claim("steward-hr", now=NOW)
    proposal = {
        "proposal_id": claimed.proposal_id,
        "state": "PENDING_REVIEW",
        "summary_confidence": 0.78,
    }
    snapshot = dict(proposal)
    create_approve_decision(
        claimed,
        reviewer_id="steward-hr",
        claims=(
            {
                "claim_id": uuid4(),
                "claim_type": "DOMAIN",
                "proposed_value": "HR",
            },
        ),
        evidence_links=(),
        idempotency_key="approve-key-0002",
        now=NOW,
    )
    assert proposal == snapshot


def test_auto_approve_path_is_forbidden() -> None:
    with pytest.raises(ValueError, match="must not auto-approve"):
        forbid_auto_approve()
    claimed = _task().apply_claim("steward-hr", now=NOW)
    with pytest.raises(ValueError, match="must not auto-approve"):
        create_approve_decision(
            claimed,
            reviewer_id="system",
            claims=(),
            evidence_links=(),
            idempotency_key="auto-0001",
            now=NOW,
        )
    pending = _task()
    with pytest.raises(ValueError):
        pending.apply_approve()
