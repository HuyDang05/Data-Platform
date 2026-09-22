"""E2E US7 Fixture G AC-035-AC-039: one winner, idempotent replay, late intake."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.ingest_review_task import IngestReviewTask
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.errors import Layer1V6ErrorCode, ReviewContractError
from data_platform.layer1.contracts.v6.review import SubmitDecisionRequest
from data_platform.layer1.domain.classification import (
    ClassificationMode,
    ClassificationStage,
    create_classification_run,
)
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.infrastructure.review.file_directory import FileReviewerDirectory
from data_platform.layer1.infrastructure.review.file_policy import FileReviewPolicy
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


class _SnapshotRepo:
    def __init__(self, unit: _ReviewUnit) -> None:
        self.unit = unit

    @contextmanager
    def transaction(self) -> Iterator[_ReviewUnit]:
        tasks = dict(self.unit.review_tasks)
        decisions = list(self.unit.decisions)
        votes = list(self.unit.votes)
        verified = list(self.unit.verified)
        eligibility = list(self.unit.eligibility)
        audits = list(self.unit.audits)
        outbox = list(self.unit.outbox)
        try:
            yield self.unit
        except Exception:
            self.unit.review_tasks = tasks
            self.unit.decisions = decisions
            self.unit.votes = votes
            self.unit.verified = verified
            self.unit.eligibility = eligibility
            self.unit.audits = audits
            self.unit.outbox = outbox
            raise


def _context(actor: str = "steward-hr") -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id=actor,
        correlation_id=CORRELATION,
    )


def _fixture_g() -> tuple[_ReviewUnit, UUID]:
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
        idempotency_key="f006-e2e-g-0001",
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
        "route_recommendation": "PENDING_REVIEW",
        "route_reason_code": "BELOW_PROVISIONAL",
    }
    claimed = ClaimReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task.id, expected_version=1, context=_context()
    )
    unit.review_tasks[task.id] = replace(claimed, version=3)
    return unit, task.id


@pytest.mark.e2e
def test_ac035_second_reviewer_same_etag_conflicts() -> None:
    unit, task_id = _fixture_g()
    submit = SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW))
    winner = submit.execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=3,
        idempotency_key="e2e-g-win-0001",
        context=_context("steward-hr"),
    )
    with pytest.raises(ReviewContractError) as error:
        submit.execute(
            task_id,
            SubmitDecisionRequest(action="APPROVE"),
            expected_version=3,
            idempotency_key="e2e-g-lose-0001",
            context=_context("steward-b"),
        )
    assert winner.created is True
    assert error.value.code == Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT
    assert len(unit.decisions) == 1


@pytest.mark.e2e
def test_ac036_idempotent_replay_keeps_decision_id() -> None:
    unit, task_id = _fixture_g()
    submit = SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW))
    first = submit.execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=3,
        idempotency_key="e2e-g-idem-0001",
        context=_context(),
    )
    replay = submit.execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=3,
        idempotency_key="e2e-g-idem-0001",
        context=_context(),
    )
    assert replay.created is False
    assert replay.decision.id == first.decision.id
    assert len(unit.decisions) == 1


@pytest.mark.e2e
def test_ac037_terminal_task_rejects_other_body() -> None:
    unit, task_id = _fixture_g()
    submit = SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW))
    first = submit.execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=3,
        idempotency_key="e2e-g-term-0001",
        context=_context(),
    )
    with pytest.raises(ReviewContractError) as error:
        submit.execute(
            task_id,
            SubmitDecisionRequest(action="REJECT", reason="too late"),
            expected_version=first.task.version,
            idempotency_key="e2e-g-term-0002",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.REVIEW_ALREADY_DECIDED


@pytest.mark.e2e
def test_ac038_audit_failure_rolls_back_verified() -> None:
    unit, task_id = _fixture_g()
    unit.fail_audit = True
    with pytest.raises(RuntimeError, match="audit failed"):
        SubmitReviewDecision(
            _SnapshotRepo(unit), FileReviewerDirectory(), FixedClock(NOW)
        ).execute(
            task_id,
            SubmitDecisionRequest(action="APPROVE"),
            expected_version=3,
            idempotency_key="e2e-g-audit-0001",
            context=_context(),
        )
    assert unit.verified == []
    assert unit.decisions == []


@pytest.mark.e2e
def test_ac039_late_callback_does_not_overwrite_decision() -> None:
    unit, task_id = _fixture_g()
    first = SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=3,
        idempotency_key="e2e-g-late-0001",
        context=_context(),
    )
    snapshot = dict(unit.decisions[0])
    task = unit.review_tasks[task_id]
    run = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=task.asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f006-e2e-late-run-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="a" * 64,
    )
    succeeded = replace(
        run,
        stage=ClassificationStage.SUCCEEDED,
        input_fingerprint=task.input_fingerprint,
    )
    unit.classifications[succeeded.id] = succeeded
    unit.proposals[succeeded.id] = {
        "proposal_id": uuid4(),
        "run_id": succeeded.id,
        "state": "PENDING_REVIEW",
        "route_recommendation": "PENDING_REVIEW",
        "route_reason_code": "BELOW_PROVISIONAL",
    }
    late = IngestReviewTask(_Repo(unit), FileReviewPolicy().load(), FixedClock(NOW)).execute(
        TENANT,
        succeeded.id,
        idempotency_key="f006-e2e-late-ingest-0001",
        correlation_id=CORRELATION,
    )
    assert late is not None and late.created is False
    assert late.task.id == first.task.id
    assert unit.decisions[0] == snapshot
    assert unit.review_tasks[task_id].status is ReviewTaskStatus.APPROVED
    assert any(item["event_type"] == "review.intake_ignored" for item in unit.outbox)
