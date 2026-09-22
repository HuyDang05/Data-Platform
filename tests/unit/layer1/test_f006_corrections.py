"""US5 FieldCorrection validation: reason, glossary, owner, retention, asset fields."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1.domain.review_decision import (
    ControlledVocabulary,
    CorrectionError,
    create_approve_with_edits_decision,
    validate_field_corrections,
)
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import QuorumStatus
from data_platform.layer1.domain.review_task import ReviewTask

NOW = datetime(2026, 9, 22, tzinfo=UTC)
PURPOSE_OLD = "Quản lý lương nhân viên"
PURPOSE_NEW = "Quản lý lương, phụ cấp và bảo hiểm xã hội của nhân viên"
VOCAB = ControlledVocabulary(
    glossary_term_ids=frozenset({"term.domain.hr", "term.concept.employee"}),
    owner_team_ids=frozenset({"team.hr-ops"}),
    steward_ids=frozenset({"steward-hr"}),
    retention_policy_ids=frozenset({"retention.employee-7y"}),
)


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
        idempotency_key="f006-edits-0001",
        created_at=NOW,
    )


def test_correction_reason_is_required() -> None:
    claim_id = uuid4()
    with pytest.raises(CorrectionError, match="REASON_REQUIRED"):
        validate_field_corrections(
            (
                {
                    "claim_id": claim_id,
                    "field_path": "purpose",
                    "new_value": PURPOSE_NEW,
                    "reason": "   ",
                },
            ),
            (
                {
                    "claim_id": claim_id,
                    "claim_type": "PURPOSE",
                    "proposed_value": PURPOSE_OLD,
                    "target_field_path": "purpose",
                },
            ),
            VOCAB,
            ("purpose",),
        )


def test_invalid_glossary_term_is_rejected() -> None:
    claim_id = uuid4()
    with pytest.raises(CorrectionError, match="GLOSSARY_TERM_INVALID"):
        validate_field_corrections(
            (
                {
                    "claim_id": claim_id,
                    "field_path": "domain",
                    "new_value": "HR",
                    "reason": "Sửa domain",
                    "controlled_ref": "term.domain.unknown",
                },
            ),
            (
                {
                    "claim_id": claim_id,
                    "claim_type": "DOMAIN",
                    "proposed_value": "HR",
                    "target_field_path": "domain",
                    "term_id": "term.domain.hr",
                },
            ),
            VOCAB,
            (),
        )


def test_invalid_owner_and_retention_are_rejected() -> None:
    owner_id = uuid4()
    retention_id = uuid4()
    claims = (
        {
            "claim_id": owner_id,
            "claim_type": "OWNER_TEAM",
            "proposed_value": "team.hr-ops",
            "target_field_path": "owner_team",
        },
        {
            "claim_id": retention_id,
            "claim_type": "RETENTION",
            "proposed_value": "retention.employee-7y",
            "target_field_path": "retention",
        },
    )
    with pytest.raises(CorrectionError, match="OWNER_REFERENCE_INVALID"):
        validate_field_corrections(
            (
                {
                    "claim_id": owner_id,
                    "field_path": "owner_team",
                    "new_value": "team.ghost",
                    "reason": "Sai owner",
                    "controlled_ref": "team.ghost",
                },
            ),
            claims,
            VOCAB,
            (),
        )
    with pytest.raises(CorrectionError, match="RETENTION_POLICY_INVALID"):
        validate_field_corrections(
            (
                {
                    "claim_id": retention_id,
                    "field_path": "retention",
                    "new_value": "retention.forever",
                    "reason": "Sai retention",
                    "controlled_ref": "retention.forever",
                },
            ),
            claims,
            VOCAB,
            (),
        )


def test_field_not_on_asset_is_invalid_correction() -> None:
    claim_id = uuid4()
    with pytest.raises(CorrectionError, match="INVALID_CORRECTION"):
        validate_field_corrections(
            (
                {
                    "claim_id": claim_id,
                    "field_path": "ghost_column",
                    "new_value": "x",
                    "reason": "Cột không tồn tại",
                },
            ),
            (
                {
                    "claim_id": claim_id,
                    "claim_type": "PII",
                    "proposed_value": "EMAIL",
                    "target_field_path": "ghost_column",
                },
            ),
            VOCAB,
            ("email",),
        )


def test_approve_with_edits_uses_human_value_and_keeps_old_value() -> None:
    claimed = _task().apply_claim("steward-hr", now=NOW)
    claim_id = uuid4()
    decision = create_approve_with_edits_decision(
        claimed,
        reviewer_id="steward-hr",
        claims=(
            {
                "claim_id": claim_id,
                "claim_type": "PURPOSE",
                "proposed_value": PURPOSE_OLD,
                "target_field_path": "purpose",
            },
        ),
        evidence_links=(),
        corrections=(
            {
                "claim_id": claim_id,
                "field_path": "purpose",
                "new_value": PURPOSE_NEW,
                "reason": "Proposal ban đầu chưa mô tả phần phụ cấp và BHXH.",
            },
        ),
        vocabulary=VOCAB,
        asset_fields=("purpose",),
        idempotency_key="edits-key-0001",
        now=NOW,
        reason="Bổ sung purpose",
    )
    assert decision.action.value == "APPROVE_WITH_EDITS"
    assert decision.proposal_unchanged is True
    assert decision.annotations[0].verified_value == PURPOSE_NEW
    correction = decision.corrections[0]
    assert correction.old_value == PURPOSE_OLD
    assert correction.new_value == PURPOSE_NEW
    assert correction.reason
    approved = claimed.apply_approve_with_edits()
    assert approved.status.value == "APPROVED_WITH_EDITS"
    assert approved.quorum_status is QuorumStatus.SATISFIED


def test_approve_with_edits_requires_body_reason() -> None:
    claimed = _task().apply_claim("steward-hr", now=NOW)
    claim_id = uuid4()
    with pytest.raises(CorrectionError, match="REASON_REQUIRED"):
        create_approve_with_edits_decision(
            claimed,
            reviewer_id="steward-hr",
            claims=(
                {
                    "claim_id": claim_id,
                    "claim_type": "PURPOSE",
                    "proposed_value": PURPOSE_OLD,
                    "target_field_path": "purpose",
                },
            ),
            evidence_links=(),
            corrections=(
                {
                    "claim_id": claim_id,
                    "field_path": "purpose",
                    "new_value": PURPOSE_NEW,
                    "reason": "Có reason từng field",
                },
            ),
            vocabulary=VOCAB,
            asset_fields=("purpose",),
            idempotency_key="edits-key-0002",
            now=NOW,
            reason=None,
        )
