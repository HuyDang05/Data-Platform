"""E2E US5 AC-025-AC-029: APPROVE_WITH_EDITS, glossary, reasons, invalid field."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.errors import Layer1V6ErrorCode, ReviewContractError
from data_platform.layer1.contracts.v6.review import FieldCorrectionInput, SubmitDecisionRequest
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.infrastructure.review.file_directory import FileReviewerDirectory
from data_platform.layer1.infrastructure.review.file_owners import load_controlled_vocabulary
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import (
    NOW,
    SOURCE_ID,
    TENANT,
    _asset,
    _Repo,
    _Source,
    _version,
)
from integration.layer1.test_f006_ingest import _ReviewUnit

CORRELATION = UUID("33333333-3333-4333-8333-333333333333")
PURPOSE_OLD = "Quản lý lương nhân viên"
PURPOSE_NEW = "Quản lý lương, phụ cấp và bảo hiểm xã hội của nhân viên"
PURPOSE_REASON = "Proposal ban đầu chưa mô tả phần phụ cấp và BHXH."


def _context() -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id="steward-hr",
        correlation_id=CORRELATION,
    )


def _prepare(
    *,
    fields: tuple[str, ...] = ("purpose", "email"),
    extra_claims: tuple[dict[str, object], ...] = (),
) -> tuple[_ReviewUnit, UUID]:
    asset_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, fields)},
        _Source(SOURCE_ID),
    )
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
    task = build_review_task(
        policy=policy,
        plan=plan,
        tenant_id=TENANT,
        asset_id=asset_id,
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=CORRELATION,
        idempotency_key="f006-e2e-edits-0001",
        created_at=NOW,
    )
    unit.insert_review_task(task)
    claim_id = uuid4()
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "PURPOSE",
            "proposed_value": PURPOSE_OLD,
            "target_field_path": "purpose",
            "verification_status": "PROPOSED",
        }
    )
    unit.claims.extend(extra_claims)
    unit.evidence.append(
        {"claim_id": claim_id, "evidence_id": "srs-1", "evidence_kind": "DOCUMENT_CONTEXT"}
    )
    unit.proposals[task.classification_run_id] = {
        "proposal_id": task.proposal_id,
        "run_id": task.classification_run_id,
        "state": "PENDING_REVIEW",
        "summary_confidence": 0.78,
        "purpose": PURPOSE_OLD,
    }
    return unit, task.id


def _claimed_submit(
    unit: _ReviewUnit, task_id: UUID
) -> tuple[SubmitReviewDecision, int]:
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    submit = SubmitReviewDecision(
        _Repo(unit), directory, clock, load_controlled_vocabulary()
    )
    return submit, claimed.version


def test_ac025_purpose_edit_verified_uses_human_value() -> None:
    unit, task_id = _prepare()
    submit, version = _claimed_submit(unit, task_id)
    claim_id = UUID(str(unit.claims[0]["claim_id"]))
    before = dict(unit.proposals[next(iter(unit.proposals))])
    result = submit.execute(
        task_id,
        SubmitDecisionRequest(
            action="APPROVE_WITH_EDITS",
            reason="Bổ sung purpose",
            corrections=(
                FieldCorrectionInput(
                    claim_id=claim_id,
                    field_path="purpose",
                    new_value=PURPOSE_NEW,
                    reason=PURPOSE_REASON,
                ),
            ),
        ),
        expected_version=version,
        idempotency_key="e2e-edits-0001",
        context=_context(),
    )
    assert result.task.status is ReviewTaskStatus.APPROVED_WITH_EDITS
    assert unit.verified[0]["verified_value"] == PURPOSE_NEW
    assert "lương" in str(unit.corrections[0]["old_value"])
    assert unit.corrections[0]["new_value"] == PURPOSE_NEW
    assert unit.proposals[next(iter(unit.proposals))] == before


def test_ac026_invalid_glossary_term_rejected() -> None:
    domain_claim = {
        "claim_id": uuid4(),
        "claim_type": "DOMAIN",
        "proposed_value": "HR",
        "target_field_path": "domain",
        "term_id": "term.domain.hr",
    }
    unit, task_id = _prepare(extra_claims=(domain_claim,))
    submit, version = _claimed_submit(unit, task_id)
    with pytest.raises(ReviewContractError) as error:
        submit.execute(
            task_id,
            SubmitDecisionRequest(
                action="APPROVE_WITH_EDITS",
                reason="Sửa domain",
                corrections=(
                    FieldCorrectionInput(
                        claim_id=UUID(str(domain_claim["claim_id"])),
                        field_path="domain",
                        new_value="Ghost",
                        reason="Term giả",
                        controlled_ref="term.domain.ghost",
                    ),
                ),
            ),
            expected_version=version,
            idempotency_key="e2e-edits-0002",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.GLOSSARY_TERM_INVALID
    assert unit.verified == []


def test_ac027_each_correction_has_old_new_reason() -> None:
    domain_claim = {
        "claim_id": uuid4(),
        "claim_type": "DOMAIN",
        "proposed_value": "HR",
        "target_field_path": "domain",
        "term_id": "term.domain.hr",
    }
    unit, task_id = _prepare(extra_claims=(domain_claim,))
    submit, version = _claimed_submit(unit, task_id)
    purpose_id = UUID(str(unit.claims[0]["claim_id"]))
    result = submit.execute(
        task_id,
        SubmitDecisionRequest(
            action="APPROVE_WITH_EDITS",
            reason="Sửa purpose và xác nhận domain",
            corrections=(
                FieldCorrectionInput(
                    claim_id=purpose_id,
                    field_path="purpose",
                    new_value=PURPOSE_NEW,
                    reason=PURPOSE_REASON,
                ),
                FieldCorrectionInput(
                    claim_id=UUID(str(domain_claim["claim_id"])),
                    field_path="domain",
                    new_value="HR",
                    reason="Giữ domain HR theo glossary đóng.",
                    controlled_ref="term.domain.hr",
                ),
            ),
        ),
        expected_version=version,
        idempotency_key="e2e-edits-0003",
        context=_context(),
    )
    assert len(result.decision.corrections) == 2
    for item in result.decision.corrections:
        assert item.old_value
        assert item.new_value
        assert item.reason


def test_ac028_missing_reason_is_rejected() -> None:
    unit, task_id = _prepare()
    submit, version = _claimed_submit(unit, task_id)
    claim_id = UUID(str(unit.claims[0]["claim_id"]))
    with pytest.raises(ReviewContractError) as error:
        submit.execute(
            task_id,
            SubmitDecisionRequest(
                action="APPROVE_WITH_EDITS",
                reason=None,
                corrections=(
                    FieldCorrectionInput(
                        claim_id=claim_id,
                        field_path="purpose",
                        new_value=PURPOSE_NEW,
                        reason=PURPOSE_REASON,
                    ),
                ),
            ),
            expected_version=version,
            idempotency_key="e2e-edits-0004",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.REASON_REQUIRED
    assert unit.verified == []


def test_ac029_unknown_field_is_invalid_correction() -> None:
    ghost = {
        "claim_id": uuid4(),
        "claim_type": "PII",
        "proposed_value": "EMAIL",
        "target_field_path": "ghost_column",
    }
    unit, task_id = _prepare(extra_claims=(ghost,))
    submit, version = _claimed_submit(unit, task_id)
    with pytest.raises(ReviewContractError) as error:
        submit.execute(
            task_id,
            SubmitDecisionRequest(
                action="APPROVE_WITH_EDITS",
                reason="Sửa field ảo",
                corrections=(
                    FieldCorrectionInput(
                        claim_id=UUID(str(ghost["claim_id"])),
                        field_path="ghost_column",
                        new_value="EMAIL",
                        reason="Cột không thuộc asset",
                    ),
                ),
            ),
            expected_version=version,
            idempotency_key="e2e-edits-0005",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.INVALID_CORRECTION
    assert unit.verified == []
