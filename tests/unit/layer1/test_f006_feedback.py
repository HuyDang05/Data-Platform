"""US9 FeedbackRecord redaction: labels and fingerprints, never secrets or excerpt."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1.domain.review_decision import (
    create_approve_decision,
    create_reject_decision,
)
from data_platform.layer1.domain.review_feedback import (
    create_feedback_record,
    sanitize_feedback_payload,
)
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.shared.observability.redaction import REDACTED

NOW = datetime(2026, 9, 22, tzinfo=UTC)
pytestmark = pytest.mark.unit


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
        idempotency_key="f006-feedback-0001",
        created_at=NOW,
    )


def test_feedback_includes_proposal_final_action_and_fingerprints() -> None:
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
                "confidence": 0.8,
            },
        ),
        evidence_links=({"claim_id": claim_id, "evidence_id": "dict-1"},),
        idempotency_key="fb-key-0001",
        now=NOW,
    )
    record = create_feedback_record(
        claimed,
        decision,
        claims=(
            {
                "claim_id": claim_id,
                "claim_type": "PURPOSE",
                "proposed_value": "payroll",
                "confidence": 0.8,
            },
        ),
        evidence_links=({"claim_id": claim_id, "evidence_id": "dict-1"},),
    )
    payload = record.payload
    assert payload["action"] == "APPROVE"
    assert payload["task_id"] == str(claimed.id)
    assert payload["decision_id"] == str(decision.id)
    assert payload["fingerprints"]["input_fingerprint"] == claimed.input_fingerprint
    claim_row = payload["claims"][0]
    assert isinstance(claim_row, dict)
    assert claim_row["proposed_value"] == "payroll"
    assert claim_row["final_value"] == "payroll"
    assert claim_row["evidence_ids"] == ["dict-1"]
    assert "excerpt" not in payload
    assert "excerpt" not in claim_row


def test_feedback_redacts_secrets_and_drops_restricted_excerpt() -> None:
    claimed = _task().apply_claim("steward-hr", now=NOW)
    claim_id = uuid4()
    decision = create_approve_decision(
        claimed,
        reviewer_id="steward-hr",
        claims=(
            {
                "claim_id": claim_id,
                "claim_type": "PURPOSE",
                "proposed_value": "password=hunter2",
            },
        ),
        evidence_links=(),
        idempotency_key="fb-key-0002",
        now=NOW,
    )
    record = create_feedback_record(
        claimed,
        decision,
        claims=(
            {
                "claim_id": claim_id,
                "claim_type": "PURPOSE",
                "proposed_value": "password=hunter2",
                "excerpt": "raw restricted sample with PII",
            },
        ),
    )
    dumped = str(record.payload)
    assert "hunter2" not in dumped
    assert "raw restricted" not in dumped
    assert "excerpt" not in dumped.casefold()
    claim_row = record.payload["claims"][0]
    assert isinstance(claim_row, dict)
    assert claim_row["proposed_value"] == REDACTED


def test_sanitize_feedback_payload_strips_token_and_excerpt_keys() -> None:
    cleaned = sanitize_feedback_payload(
        {
            "action": "REJECT",
            "token": "super-secret-token",
            "excerpt": "SSN 123-45-6789",
            "reason": "Bearer eyJhbGciOiJIUzI1NiJ9.aaa.bbb",
        }
    )
    assert "token" not in cleaned
    assert "excerpt" not in cleaned
    assert "super-secret-token" not in str(cleaned)
    assert REDACTED in str(cleaned["reason"])


def test_reject_feedback_stores_rejection_not_final_value() -> None:
    claimed = _task().apply_claim("steward-hr", now=NOW)
    claim_id = uuid4()
    decision = create_reject_decision(
        claimed,
        reviewer_id="steward-hr",
        claims=({"claim_id": claim_id, "claim_type": "DOMAIN", "proposed_value": "Sales"},),
        idempotency_key="fb-key-0003",
        now=NOW,
        reason="Evidence không đủ",
    )
    record = create_feedback_record(
        claimed,
        decision,
        claims=({"claim_id": claim_id, "claim_type": "DOMAIN", "proposed_value": "Sales"},),
    )
    assert record.payload["action"] == "REJECT"
    assert record.payload["rejection"] == "Evidence không đủ"
    assert record.payload["claims"][0]["final_value"] is None
