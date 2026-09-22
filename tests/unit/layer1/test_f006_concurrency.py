"""US7 concurrency: stale If-Match, idempotent replay, terminal reject."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.reassign_review_task import ReassignReviewTask
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.errors import Layer1V6ErrorCode, ReviewContractError
from data_platform.layer1.contracts.v6.review import ReassignRequest, SubmitDecisionRequest
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import assert_expected_version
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


def _context(actor: str = "steward-hr") -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id=actor,
        correlation_id=CORRELATION,
    )


def _claimed_at_version(version: int = 3) -> tuple[_ReviewUnit, UUID, int]:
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
        idempotency_key="f006-concurrency-0001",
        created_at=NOW,
    )
    unit.insert_review_task(task)
    unit.claims.append(
        {
            "claim_id": uuid4(),
            "claim_type": "PURPOSE",
            "proposed_value": "payroll",
            "target_field_path": "purpose",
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
    unit.review_tasks[task.id] = replace(claimed, version=version)
    return unit, task.id, version


@pytest.mark.unit
def test_stale_etag_is_version_conflict() -> None:
    with pytest.raises(ValueError, match="REVIEW_VERSION_CONFLICT"):
        assert_expected_version(4, 3)
    unit, task_id, version = _claimed_at_version()
    with pytest.raises(ReviewContractError) as error:
        SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
            task_id,
            SubmitDecisionRequest(action="APPROVE"),
            expected_version=version - 1,
            idempotency_key="conc-stale-0001",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT
    assert len(unit.decisions) == 0


@pytest.mark.unit
def test_duplicate_idempotency_key_returns_same_decision() -> None:
    unit, task_id, version = _claimed_at_version()
    submit = SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW))
    first = submit.execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=version,
        idempotency_key="conc-idem-0001",
        context=_context(),
    )
    replay = submit.execute(
        task_id,
        SubmitDecisionRequest(action="REJECT", reason="ignored on replay"),
        expected_version=1,
        idempotency_key="conc-idem-0001",
        context=_context(),
    )
    assert replay.created is False
    assert replay.decision.id == first.decision.id
    assert len(unit.decisions) == 1


@pytest.mark.unit
def test_claim_and_reassign_reject_stale_version() -> None:
    unit, task_id, version = _claimed_at_version()
    with pytest.raises(ReviewContractError) as error:
        ClaimReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
            task_id, expected_version=version - 1, context=_context()
        )
    assert error.value.code == Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT
    with pytest.raises(ReviewContractError) as reassign_error:
        ReassignReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
            task_id,
            ReassignRequest(to_actor_id="steward-b", reason="handoff"),
            expected_version=version - 1,
            context=_context("admin-platform"),
        )
    assert reassign_error.value.code == Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT


@pytest.mark.unit
def test_terminal_task_rejects_new_decision() -> None:
    unit, task_id, version = _claimed_at_version()
    submit = SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW))
    first = submit.execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=version,
        idempotency_key="conc-term-0001",
        context=_context(),
    )
    with pytest.raises(ReviewContractError) as error:
        submit.execute(
            task_id,
            SubmitDecisionRequest(action="REJECT", reason="too late"),
            expected_version=first.task.version,
            idempotency_key="conc-term-0002",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.REVIEW_ALREADY_DECIDED
    assert len(unit.decisions) == 1
