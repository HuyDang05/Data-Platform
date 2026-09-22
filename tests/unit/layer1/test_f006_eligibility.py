"""US2 eligibility: tenant, domain, role, GOVERNANCE_DEFAULT, lost rights."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1.domain.eligibility import (
    EligibilityError,
    ReviewerProfile,
    assert_can_claim,
    assert_can_decide,
    assert_can_reassign,
    can_see_task,
    must_release_lost_rights,
)
from data_platform.layer1.domain.review_policy import (
    ReviewPolicy,
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_task import ReviewTask

NOW = datetime(2026, 9, 22, tzinfo=UTC)


def _policy() -> ReviewPolicy:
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


def _task(*, domain: str | None = "HR", tenant: str = "synthetic-tenant") -> ReviewTask:
    policy = _policy()
    plan = plan_review_intake(
        policy,
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain=domain,
    )
    return build_review_task(
        policy=policy,
        plan=plan,
        tenant_id=tenant,
        asset_id=uuid4(),
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=uuid4(),
        idempotency_key="f006-elig-0001",
        created_at=NOW,
    )


def _hr() -> ReviewerProfile:
    return ReviewerProfile(
        "steward-hr", ("DATA_STEWARD", "DOMAIN_REVIEWER"), ("HR",), True
    )


def _crm() -> ReviewerProfile:
    return ReviewerProfile(
        "steward-crm", ("DATA_STEWARD", "DOMAIN_REVIEWER"), ("Customer", "CRM"), True
    )


def _gov() -> ReviewerProfile:
    return ReviewerProfile(
        "steward-gov", ("DATA_STEWARD", "SECURITY_REVIEWER"), ("GOVERNANCE_DEFAULT",), True
    )


def _admin() -> ReviewerProfile:
    return ReviewerProfile(
        "admin-platform",
        ("PLATFORM_ADMIN",),
        ("HR", "Customer", "GOVERNANCE_DEFAULT"),
        True,
        can_reassign=True,
    )


def test_hr_steward_sees_hr_not_crm_or_other_tenant() -> None:
    hr_task = _task(domain="HR")
    crm_task = _task(domain="Customer")
    other = _task(domain="HR", tenant="alternate-tenant")
    assert can_see_task(hr_task, _hr(), "synthetic-tenant")
    assert not can_see_task(crm_task, _hr(), "synthetic-tenant")
    assert not can_see_task(other, _hr(), "synthetic-tenant")


def test_governance_default_visible_only_to_gov_queue() -> None:
    task = _task(domain=None)
    assert task.required_domain == "GOVERNANCE_DEFAULT"
    assert can_see_task(task, _gov(), "synthetic-tenant")
    assert not can_see_task(task, _hr(), "synthetic-tenant")
    assert can_see_task(task, _admin(), "synthetic-tenant")


def test_claim_denied_outside_domain_or_missing_reviewer() -> None:
    task = _task(domain="HR")
    with pytest.raises(EligibilityError, match="REVIEW_SCOPE_DENIED"):
        assert_can_claim(task, _crm(), "synthetic-tenant")
    with pytest.raises(EligibilityError, match="REVIEWER_NOT_ELIGIBLE"):
        assert_can_claim(task, None, "synthetic-tenant")
    with pytest.raises(EligibilityError, match="NOT_FOUND"):
        assert_can_claim(task, _hr(), "alternate-tenant")


def test_reassign_requires_reason_and_admin() -> None:
    task = _task(domain="HR")
    with pytest.raises(EligibilityError, match="REASON_REQUIRED"):
        assert_can_reassign(task, _admin(), _hr(), "synthetic-tenant", reason="  ")
    with pytest.raises(EligibilityError, match="REVIEWER_NOT_ELIGIBLE"):
        assert_can_reassign(task, _hr(), _hr(), "synthetic-tenant", reason="coverage")
    assert_can_reassign(task, _admin(), _hr(), "synthetic-tenant", reason="load balance")


def test_lost_rights_release_and_block_decide() -> None:
    claimed = _task(domain="HR").apply_claim("steward-hr", now=NOW)
    inactive = ReviewerProfile(
        "steward-hr", ("DATA_STEWARD", "DOMAIN_REVIEWER"), ("HR",), False
    )
    assert must_release_lost_rights(claimed, inactive, "synthetic-tenant")
    with pytest.raises(EligibilityError, match="REVIEWER_NOT_ELIGIBLE"):
        assert_can_decide(claimed, inactive, "synthetic-tenant")
    assert not must_release_lost_rights(claimed, _hr(), "synthetic-tenant")
