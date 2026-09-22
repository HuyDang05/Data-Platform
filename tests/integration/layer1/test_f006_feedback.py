"""AC-046-AC-047: persist FeedbackRecord after Fixture A/D decisions; no secrets."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.v6.review import FieldCorrectionInput, SubmitDecisionRequest
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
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
REJECT_REASON = "Evidence không đủ và đề xuất Domain Sales không khớp ngữ cảnh."


def _context(actor: str = "steward-hr") -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id=actor,
        correlation_id=CORRELATION,
    )


def _policy() -> dict[str, object]:
    return {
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


def _seed(
    *,
    domain: str,
    key: str,
    fields: tuple[str, ...] = ("purpose",),
    claim_type: str = "PURPOSE",
    proposed: str = PURPOSE_OLD,
    field_path: str = "purpose",
) -> tuple[_ReviewUnit, UUID]:
    asset_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, fields)},
        _Source(SOURCE_ID),
    )
    policy = load_review_policy(_policy())
    plan = plan_review_intake(
        policy,
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain=domain,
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
        idempotency_key=key,
        created_at=NOW,
    )
    unit.insert_review_task(task)
    unit.claims.append(
        {
            "claim_id": uuid4(),
            "claim_type": claim_type,
            "proposed_value": proposed,
            "target_field_path": field_path,
            "confidence": 0.7,
            "excerpt": "password=should-never-export",
        }
    )
    unit.proposals[task.classification_run_id] = {
        "proposal_id": task.proposal_id,
        "run_id": task.classification_run_id,
        "state": "PENDING_REVIEW",
    }
    claimed = ClaimReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task.id, expected_version=1, context=_context()
    )
    unit.review_tasks[task.id] = claimed
    return unit, task.id


@pytest.mark.integration
def test_ac046_approve_with_edits_writes_feedback_row() -> None:
    unit, task_id = _seed(domain="HR", key="f006-fb-a-0001")
    task = unit.review_tasks[task_id]
    claim_id = UUID(str(unit.claims[0]["claim_id"]))
    result = SubmitReviewDecision(
        _Repo(unit),
        FileReviewerDirectory(),
        FixedClock(NOW),
        vocabulary=load_controlled_vocabulary(),
    ).execute(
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
        expected_version=task.version,
        idempotency_key="fb-a-0001",
        context=_context(),
    )
    assert len(unit.feedback) == 1
    row = unit.feedback[0]
    payload = row["payload"]
    assert row["decision_id"] == result.decision.id
    assert row["task_id"] == task_id
    assert payload["action"] == "APPROVE_WITH_EDITS"
    assert payload["claims"][0]["proposed_value"] == PURPOSE_OLD
    assert payload["claims"][0]["final_value"] == PURPOSE_NEW
    assert payload["fingerprints"]["policy_version"] == "review-policy-f006-v1"
    assert payload["corrections"][0]["reason"] == PURPOSE_REASON


@pytest.mark.integration
def test_ac047_feedback_omits_secret_and_restricted_excerpt() -> None:
    unit, task_id = _seed(
        domain="HR",
        key="f006-fb-d-0001",
        fields=("purpose",),
        claim_type="DOMAIN",
        proposed="Sales",
        field_path="domain",
    )
    task = unit.review_tasks[task_id]
    SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task_id,
        SubmitDecisionRequest(action="REJECT", reason=REJECT_REASON),
        expected_version=task.version,
        idempotency_key="fb-d-0001",
        context=_context(),
    )
    dumped = str(unit.feedback)
    assert "password=should-never-export" not in dumped
    assert "excerpt" not in dumped.casefold()
    payload = unit.feedback[0]["payload"]
    assert payload["action"] == "REJECT"
    assert payload["rejection"] == REJECT_REASON
    assert payload["claims"][0]["final_value"] is None
    assert payload["task_id"] == str(task_id)
    assert payload["decision_id"] == str(unit.decisions[0]["id"])
