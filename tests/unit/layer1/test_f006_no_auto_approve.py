"""P1 invariant: overdue reviews must not auto-approve; no SLA auto-approve worker."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from data_platform.layer1.domain.review_decision import create_approve_decision
from data_platform.layer1.domain.review_policy import assert_no_auto_approve, load_review_policy
from data_platform.layer1.domain.review_states import forbid_auto_approve, is_decidable
from data_platform.layer1.domain.review_task import (
    ReviewerRole,
    ReviewPriority,
    ReviewType,
    create_review_task,
)

NOW = datetime(2026, 9, 22, tzinfo=UTC)
_WORKERS = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "data_platform"
    / "layer1"
    / "workers"
)


def _payload(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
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
    values.update(overrides)
    return values


@pytest.mark.unit
def test_policy_rejects_auto_approve_false() -> None:
    with pytest.raises(ValueError, match="no_auto_approve"):
        load_review_policy(_payload(no_auto_approve=False))
    policy = load_review_policy(_payload())
    assert_no_auto_approve(policy)
    with pytest.raises(ValueError, match="auto-approve"):
        forbid_auto_approve()


@pytest.mark.unit
def test_overdue_claimed_task_stays_decidable_without_system_approve() -> None:
    task = create_review_task(
        tenant_id="local-demo",
        asset_id=uuid4(),
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        review_type=ReviewType.SEMANTIC_REVIEW,
        reason_codes=("BELOW_PROVISIONAL",),
        required_domain="HR",
        required_role=ReviewerRole.DATA_STEWARD,
        required_approval_count=1,
        priority=ReviewPriority.NORMAL,
        sla_due_at=NOW - timedelta(hours=1),
        policy_version="review-policy-f006-v1",
        correlation_id=uuid4(),
        idempotency_key="f006-overdue-0001",
        created_at=NOW - timedelta(hours=49),
    )
    claimed = task.apply_claim("steward-hr", now=NOW)
    assert is_decidable(claimed.status)
    with pytest.raises(ValueError, match="auto-approve"):
        create_approve_decision(
            claimed,
            reviewer_id="system",
            claims=(),
            evidence_links=(),
            idempotency_key="auto-0001",
            now=NOW,
        )


@pytest.mark.unit
def test_layer1_workers_have_no_auto_approve_job() -> None:
    texts = [path.read_text(encoding="utf-8") for path in _WORKERS.glob("*.py")]
    blob = "\n".join(texts).casefold()
    assert "auto_approve" not in blob
    assert "auto-approve" not in blob
