"""US6 REJECT and REQUEST_MORE_CONTEXT: reason required, reject has no verified."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1.domain.review_decision import (
    CorrectionError,
    create_more_context_decision,
    create_reject_decision,
)
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import QuorumStatus
from data_platform.layer1.domain.review_task import ReviewTask

NOW = datetime(2026, 9, 22, tzinfo=UTC)
REJECT_REASON = (
    "Evidence không đủ và đề xuất Domain Sales không khớp ngữ cảnh reviewer."
)
GAP = "ContextPackage rỗng; cần Data Dictionary hoặc SRS."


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
        known_domain="SALES",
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
        idempotency_key="f006-reject-0001",
        created_at=NOW,
    )


def test_reject_requires_reason_and_creates_no_verified() -> None:
    claimed = _task().apply_claim("steward-hr", now=NOW)
    claim_id = uuid4()
    with pytest.raises(CorrectionError, match="REASON_REQUIRED"):
        create_reject_decision(
            claimed,
            reviewer_id="steward-hr",
            claims=({"claim_id": claim_id, "claim_type": "DOMAIN", "proposed_value": "Sales"},),
            idempotency_key="reject-key-0001",
            now=NOW,
            reason=None,
        )
    decision = create_reject_decision(
        claimed,
        reviewer_id="steward-hr",
        claims=({"claim_id": claim_id, "claim_type": "DOMAIN", "proposed_value": "Sales"},),
        idempotency_key="reject-key-0002",
        now=NOW,
        reason=REJECT_REASON,
    )
    assert decision.action.value == "REJECT"
    assert decision.annotations == ()
    assert decision.publish_eligible is False
    assert claim_id in decision.rejected_claim_ids
    rejected = claimed.apply_reject()
    assert rejected.status.value == "REJECTED"
    assert rejected.quorum_status is QuorumStatus.SATISFIED


def test_request_more_context_requires_reason_and_gap() -> None:
    claimed = _task().apply_claim("steward-hr", now=NOW)
    claim_id = uuid4()
    claims = ({"claim_id": claim_id, "claim_type": "PURPOSE", "proposed_value": "unknown"},)
    with pytest.raises(CorrectionError, match="REASON_REQUIRED"):
        create_more_context_decision(
            claimed,
            reviewer_id="steward-hr",
            claims=claims,
            idempotency_key="ctx-key-0001",
            now=NOW,
            reason="Thiếu evidence",
            missing_information=None,
        )
    decision = create_more_context_decision(
        claimed,
        reviewer_id="steward-hr",
        claims=claims,
        idempotency_key="ctx-key-0002",
        now=NOW,
        reason="Thiếu evidence cho proposal",
        missing_information=GAP,
    )
    assert decision.action.value == "REQUEST_MORE_CONTEXT"
    assert decision.annotations == ()
    assert decision.missing_information == GAP
    waiting = claimed.apply_more_context()
    assert waiting.status.value == "MORE_CONTEXT"
    assert waiting.quorum_status is QuorumStatus.PENDING
