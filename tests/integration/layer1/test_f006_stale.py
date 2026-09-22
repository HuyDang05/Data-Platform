"""Fixture F: submit on superseded evidence becomes STALE / EVIDENCE_STALE."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.get_decision_package import GetDecisionPackage
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.errors import Layer1V6ErrorCode, ReviewContractError
from data_platform.layer1.contracts.v6.review import SubmitDecisionRequest
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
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


def _prepare() -> tuple[_ReviewUnit, UUID, int]:
    asset_id = uuid4()
    claim_id = uuid4()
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
    run_id = uuid4()
    task = build_review_task(
        policy=policy,
        plan=plan,
        tenant_id=TENANT,
        asset_id=asset_id,
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=run_id,
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=CORRELATION,
        idempotency_key="f006-stale-int-0001",
        created_at=NOW,
    )
    unit.insert_review_task(task)
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "PURPOSE",
            "proposed_value": "payroll",
            "target_field_path": "purpose",
        }
    )
    unit.proposals[run_id] = {
        "proposal_id": task.proposal_id,
        "run_id": run_id,
        "state": "PENDING_REVIEW",
    }
    unit.evidence.append(
        {
            "claim_id": claim_id,
            "evidence_id": "old-srs",
            "evidence_kind": "DOCUMENT_CONTEXT",
        }
    )
    package_id = uuid4()
    run = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f006-stale-run-0001",
        versions=default_component_versions(context_package_id=package_id),
        now=NOW,
        run_id=run_id,
        schema_fingerprint="e" * 64,
    )
    unit.classifications[run_id] = run
    unit.packages[package_id] = {
        "evidence": [
            {
                "evidence_id": "old-srs",
                "excerpt": "legacy purpose",
                "document_title": "SRS",
                "source_asset_version": 0,
                "superseded": True,
            }
        ]
    }
    claimed = ClaimReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task.id, expected_version=1, context=_context()
    )
    return unit, task.id, claimed.version


@pytest.mark.integration
def test_submit_superseded_evidence_is_stale() -> None:
    unit, task_id, version = _prepare()
    with pytest.raises(ReviewContractError) as error:
        SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
            task_id,
            SubmitDecisionRequest(action="APPROVE"),
            expected_version=version,
            idempotency_key="stale-f-0001",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.EVIDENCE_STALE
    assert unit.verified == []
    assert unit.decisions == []
    assert unit.review_tasks[task_id].status is ReviewTaskStatus.STALE


@pytest.mark.integration
def test_open_package_persists_stale_for_superseded_evidence() -> None:
    unit, task_id, _version = _prepare()
    package = GetDecisionPackage(_Repo(unit), FileReviewerDirectory()).execute(
        task_id, context=_context()
    )
    assert package.stale is True
    assert package.task.status is ReviewTaskStatus.STALE
    assert unit.review_tasks[task_id].status is ReviewTaskStatus.STALE
