"""E2E US8 Fixture F/C AC-018, AC-043-AC-045: stale block, re-review, unrelated fields."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.get_decision_package import GetDecisionPackage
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
from data_platform.layer1.domain.review_freshness import (
    evaluate_review_freshness,
    impacted_verified_paths,
)
from data_platform.layer1.domain.review_policy import (
    ReviewPolicy,
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import ReviewType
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


def _context() -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id="steward-hr",
        correlation_id=CORRELATION,
    )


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


def _fixture_f() -> tuple[_ReviewUnit, UUID, int]:
    asset_id = uuid4()
    claim_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose",))},
        _Source(SOURCE_ID),
    )
    plan = plan_review_intake(
        _policy(),
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain="HR",
    )
    run_id = uuid4()
    task = build_review_task(
        policy=_policy(),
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
        idempotency_key="f006-e2e-f-0001",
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
    unit.proposals[run_id] = {"proposal_id": task.proposal_id, "run_id": run_id}
    unit.evidence.append(
        {"claim_id": claim_id, "evidence_id": "old-srs", "evidence_kind": "DOCUMENT_CONTEXT"}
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
        idempotency_key="f006-e2e-f-run-0001",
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
                "excerpt": "legacy",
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


@pytest.mark.e2e
def test_ac018_ac043_superseded_evidence_blocks_approve() -> None:
    unit, task_id, _claimed_version = _fixture_f()
    package = GetDecisionPackage(_Repo(unit), FileReviewerDirectory()).execute(
        task_id, context=_context()
    )
    assert package.stale is True
    assert package.task.status is ReviewTaskStatus.STALE
    with pytest.raises(ReviewContractError) as error:
        SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
            task_id,
            SubmitDecisionRequest(action="APPROVE"),
            expected_version=package.task.version,
            idempotency_key="e2e-f-0001",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.EVIDENCE_STALE
    assert unit.verified == []


@pytest.mark.e2e
def test_ac044_stale_verified_creates_linked_rereview() -> None:
    asset_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose", "domain"))},
        _Source(SOURCE_ID),
    )
    plan = plan_review_intake(
        _policy(),
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain="HR",
    )
    task = build_review_task(
        policy=_policy(),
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
        idempotency_key="f006-e2e-c-0001",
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
    first = SubmitReviewDecision(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task.id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=claimed.version,
        idempotency_key="e2e-c-approve-0001",
        context=_context(),
    )
    snapshot = dict(unit.decisions[0])
    run = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f006-e2e-stale-verified-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="9" * 64,
    )
    succeeded = replace(run, stage=ClassificationStage.SUCCEEDED)
    unit.classifications[succeeded.id] = succeeded
    unit.claims.append(
        {
            "claim_id": uuid4(),
            "claim_type": "PURPOSE",
            "proposed_value": "payroll v2",
            "target_field_path": "purpose",
        }
    )
    unit.proposals[succeeded.id] = {
        "proposal_id": uuid4(),
        "run_id": succeeded.id,
        "state": "PENDING_REVIEW",
        "route_recommendation": "PENDING_REVIEW",
        "route_reason_code": "BELOW_PROVISIONAL",
    }
    second = IngestReviewTask(_Repo(unit), FileReviewPolicy().load(), FixedClock(NOW)).execute(
        TENANT,
        succeeded.id,
        idempotency_key="f006-e2e-stale-verified-ingest-0001",
        correlation_id=CORRELATION,
    )
    assert second is not None and second.created is True
    assert second.task.review_type is ReviewType.STALE_REVERIFICATION
    assert unit.decisions[0] == snapshot
    assert unit.reverification_links[0]["previous_task_id"] == first.task.id
    assert any(item.get("status") == "STALE" for item in unit.verified)


@pytest.mark.e2e
def test_ac045_unrelated_field_does_not_stale_all_annotations() -> None:
    verified = (
        {"field_path": "purpose", "status": "VERIFIED"},
        {"field_path": "domain", "verified_value": "Finance", "status": "VERIFIED"},
    )
    task = build_review_task(
        policy=_policy(),
        plan=plan_review_intake(
            _policy(),
            recommendation="PENDING_REVIEW",
            reason_code="HIGH_CONFLICT",
            high_conflict=True,
            known_domain="HR",
        ),
        tenant_id=TENANT,
        asset_id=uuid4(),
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("HIGH_CONFLICT",),
        correlation_id=CORRELATION,
        idempotency_key="f006-e2e-c-unrelated-0001",
        created_at=NOW,
    )
    result = evaluate_review_freshness(
        task,
        claims=({"claim_type": "DOMAIN", "target_field_path": "domain", "proposed_value": "HR"},),
        verified=verified,
        current_asset_version=2,
        changed_field_paths=("department_code",),
    )
    assert result.stale is False
    assert impacted_verified_paths(verified, changed_field_paths=("department_code",)) == ()
    assert verified[1]["verified_value"] == "Finance"
    assert verified[1]["status"] == "VERIFIED"
