"""E2E US4 AC-020-AC-024: APPROVE verified, proposal unchanged, decided + eligibility."""

from __future__ import annotations

from uuid import UUID, uuid4

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.v6.review import SubmitDecisionRequest
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.infrastructure.review.file_directory import FileReviewerDirectory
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


def _context() -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id="steward-hr",
        correlation_id=CORRELATION,
    )


def _prepare() -> tuple[_ReviewUnit, UUID]:
    asset_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose",))},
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
        idempotency_key="f006-e2e-approve-0001",
        created_at=NOW,
    )
    unit.insert_review_task(task)
    claim_id = uuid4()
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "PURPOSE",
            "proposed_value": "payroll",
            "target_field_path": "purpose",
            "verification_status": "PROPOSED",
        }
    )
    unit.evidence.append(
        {"claim_id": claim_id, "evidence_id": "srs-1", "evidence_kind": "DOCUMENT_CONTEXT"}
    )
    unit.proposals[task.classification_run_id] = {
        "proposal_id": task.proposal_id,
        "run_id": task.classification_run_id,
        "state": "PENDING_REVIEW",
        "summary_confidence": 0.78,
        "route_recommendation": "PENDING_REVIEW",
    }
    return unit, task.id


def test_ac020_approve_creates_verified_with_trace() -> None:
    unit, task_id = _prepare()
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    result = SubmitReviewDecision(_Repo(unit), directory, clock).execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=claimed.version,
        idempotency_key="e2e-approve-0001",
        context=_context(),
    )
    annotation = unit.verified[0]
    assert annotation["status"] == "VERIFIED"
    assert annotation["proposal_id"] == claimed.proposal_id
    assert annotation["decision_id"] == result.decision.id
    assert annotation["verified_at"] == NOW


def test_ac021_proposal_row_is_unchanged() -> None:
    unit, task_id = _prepare()
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    before = dict(unit.proposals[claimed.classification_run_id])
    SubmitReviewDecision(_Repo(unit), directory, clock).execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=claimed.version,
        idempotency_key="e2e-approve-0002",
        context=_context(),
    )
    after = unit.load_annotation_proposal(TENANT, claimed.classification_run_id)
    assert after == before


def test_ac022_023_024_one_decided_event_eligibility_no_catalog_publish() -> None:
    unit, task_id = _prepare()
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    result = SubmitReviewDecision(_Repo(unit), directory, clock).execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=claimed.version,
        idempotency_key="e2e-approve-0003",
        context=_context(),
    )
    replay = SubmitReviewDecision(_Repo(unit), directory, clock).execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=claimed.version,
        idempotency_key="e2e-approve-0003",
        context=_context(),
    )
    decided = [item for item in unit.outbox if item.get("event_type") == "review.decided"]
    assert len(decided) == 1
    assert replay.created is False
    assert result.decision.publish_eligible is True
    assert unit.eligibility[0]["eligible"] is True
    assert "openmetadata" not in str(unit.eligibility).casefold()
    assert result.task.status is ReviewTaskStatus.APPROVED
    assert result.decision.proposal_unchanged is True
