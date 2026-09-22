"""US8 stale impact: evidence, asset, proposal fingerprints; unrelated fields stay current."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from data_platform.layer1.domain.review_freshness import (
    FreshnessCode,
    evaluate_review_freshness,
    impacted_verified_paths,
)
from data_platform.layer1.domain.review_policy import load_review_policy, plan_review_intake
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import (
    ReviewerRole,
    ReviewPriority,
    ReviewTask,
    ReviewType,
    create_review_task,
)

NOW = datetime(2026, 9, 22, tzinfo=UTC)
pytestmark = pytest.mark.unit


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
        "reason_codes": ("BELOW_PROVISIONAL",),
        "required_domain": "HR",
        "required_role": ReviewerRole.DATA_STEWARD,
        "required_approval_count": 1,
        "priority": ReviewPriority.NORMAL,
        "sla_due_at": NOW + timedelta(hours=48),
        "policy_version": "review-policy-f006-v1",
        "correlation_id": uuid4(),
        "idempotency_key": "f006-stale-0001",
        "created_at": NOW,
    }
    values.update(overrides)
    return create_review_task(**values)  # type: ignore[arg-type]


def test_superseded_evidence_is_evidence_stale() -> None:
    result = evaluate_review_freshness(
        _task(),
        evidence_items=({"evidence_id": "old-srs", "superseded": True},),
        claims=({"claim_type": "PURPOSE", "target_field_path": "purpose"},),
    )
    assert result.stale is True
    assert result.code is FreshnessCode.EVIDENCE_STALE


def test_evidence_fingerprint_mismatch_is_stale() -> None:
    result = evaluate_review_freshness(
        _task(),
        current_evidence_fingerprint="c" * 64,
    )
    assert result.code is FreshnessCode.EVIDENCE_STALE


def test_asset_input_fingerprint_mismatch_is_asset_stale() -> None:
    result = evaluate_review_freshness(
        _task(),
        current_input_fingerprint="d" * 64,
    )
    assert result.code is FreshnessCode.ASSET_VERSION_STALE


def test_proposal_id_mismatch_is_proposal_stale() -> None:
    result = evaluate_review_freshness(
        _task(),
        current_proposal_id=uuid4(),
    )
    assert result.code is FreshnessCode.PROPOSAL_VERSION_STALE


def test_newer_asset_version_stales_only_impacted_fields() -> None:
    verified = (
        {"field_path": "purpose", "verified_value": "payroll", "status": "VERIFIED"},
        {"field_path": "domain", "verified_value": "HR", "status": "VERIFIED"},
    )
    result = evaluate_review_freshness(
        _task(),
        claims=({"claim_type": "PURPOSE", "target_field_path": "purpose"},),
        verified=verified,
        current_asset_version=2,
        changed_field_paths=("purpose",),
    )
    assert result.code is FreshnessCode.ASSET_VERSION_STALE
    assert result.impacted_verified_paths == ("purpose",)


def test_unrelated_schema_field_does_not_stale_all_annotations() -> None:
    verified = (
        {"field_path": "purpose", "status": "VERIFIED"},
        {"field_path": "domain", "status": "VERIFIED"},
    )
    result = evaluate_review_freshness(
        _task(),
        claims=({"claim_type": "PURPOSE", "target_field_path": "purpose"},),
        verified=verified,
        current_asset_version=2,
        changed_field_paths=("department_code",),
    )
    assert result.stale is False
    assert result.code is FreshnessCode.CURRENT
    assert impacted_verified_paths(verified, changed_field_paths=("department_code",)) == ()


def test_claimed_task_can_transition_to_stale() -> None:
    claimed = _task()
    claimed = claimed.apply_claim("steward-hr", now=NOW)
    stale = claimed.apply_stale()
    assert stale.status is ReviewTaskStatus.STALE
    assert stale.version == claimed.version + 1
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
        reason_code="STALE_VERIFIED",
    )
    assert plan.review_type.value == "STALE_REVERIFICATION"
