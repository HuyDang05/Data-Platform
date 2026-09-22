"""REQUEST_MORE_CONTEXT emits review.context_requested and never retrieve/classify."""

from __future__ import annotations

from dataclasses import dataclass, replace
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.ingest_review_task import IngestReviewTask
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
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

GAP = "ContextPackage rỗng; cần Data Dictionary hoặc SRS."
REASON = "Thiếu evidence và context package rỗng."


@dataclass
class _SpyUnit(_ReviewUnit):
    retrieve_calls: int = 0
    classify_calls: int = 0

    def get_context_package_payload(
        self, tenant_id: str, package_id: UUID
    ) -> dict[str, object] | None:
        self.retrieve_calls += 1
        return super().get_context_package_payload(tenant_id, package_id)

    def complete_classify_success(self, *args: object, **kwargs: object) -> bool:
        self.classify_calls += 1
        return super().complete_classify_success(*args, **kwargs)  # type: ignore[misc]


def _context(actor: str = "steward-hr") -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id=actor,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
    )


def _policy_payload() -> dict[str, object]:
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


def _seed_task(unit: _ReviewUnit) -> UUID:
    policy = load_review_policy(_policy_payload())
    plan = plan_review_intake(
        policy,
        recommendation="NEEDS_MORE_CONTEXT",
        reason_code="BELOW_CONTEXT_THRESHOLD",
        known_domain="HR",
    )
    asset_id = next(iter(unit.assets))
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
        reason_codes=("BELOW_CONTEXT_THRESHOLD",),
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f006-more-ctx-int-0001",
        created_at=NOW,
    )
    unit.insert_review_task(task)
    claim_id = uuid4()
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "PURPOSE",
            "proposed_value": "unknown",
            "target_field_path": "purpose",
        }
    )
    unit.proposals[task.classification_run_id] = {
        "proposal_id": task.proposal_id,
        "run_id": task.classification_run_id,
        "state": "PENDING_REVIEW",
        "route_recommendation": "NEEDS_MORE_CONTEXT",
        "route_reason_code": "BELOW_CONTEXT_THRESHOLD",
    }
    return task.id


@pytest.mark.integration
def test_more_context_writes_outbox_without_retrieve_or_classify() -> None:
    asset_id = uuid4()
    unit = _SpyUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose",))},
        _Source(SOURCE_ID),
    )
    task_id = _seed_task(unit)
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    result = SubmitReviewDecision(_Repo(unit), directory, clock).execute(
        task_id,
        SubmitDecisionRequest(
            action="REQUEST_MORE_CONTEXT",
            reason=REASON,
            missing_information=GAP,
        ),
        expected_version=claimed.version,
        idempotency_key="more-ctx-idem-0001",
        context=_context(),
    )
    assert result.task.status is ReviewTaskStatus.MORE_CONTEXT
    assert unit.verified == []
    assert unit.eligibility == []
    assert unit.outbox[-1]["event_type"] == "review.context_requested"
    payload = unit.outbox[-1]["payload"]
    assert isinstance(payload, dict)
    assert payload["missing_information"] == GAP
    assert payload["reason"] == REASON
    assert unit.retrieve_calls == 0
    assert unit.classify_calls == 0


@pytest.mark.integration
def test_new_proposal_ingest_links_without_overwriting_decision() -> None:
    asset_id = uuid4()
    unit = _SpyUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose",))},
        _Source(SOURCE_ID),
    )
    task_id = _seed_task(unit)
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    first = SubmitReviewDecision(_Repo(unit), directory, clock).execute(
        task_id,
        SubmitDecisionRequest(
            action="REQUEST_MORE_CONTEXT",
            reason=REASON,
            missing_information=GAP,
        ),
        expected_version=claimed.version,
        idempotency_key="more-ctx-idem-0002",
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
        idempotency_key="f006-rereview-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    succeeded = replace(run, stage=ClassificationStage.SUCCEEDED)
    unit.classifications[succeeded.id] = succeeded
    proposal_id = uuid4()
    unit.proposals[succeeded.id] = {
        "proposal_id": proposal_id,
        "run_id": succeeded.id,
        "state": "PENDING_REVIEW",
        "route_recommendation": "PENDING_REVIEW",
        "route_reason_code": "BELOW_PROVISIONAL",
    }
    second = IngestReviewTask(_Repo(unit), FileReviewPolicy().load(), clock).execute(
        TENANT,
        succeeded.id,
        idempotency_key="f006-rereview-ingest-0001",
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
    )
    assert second is not None
    assert second.created is True
    assert second.task.id != first.task.id
    assert len(unit.review_tasks) == 2
    assert unit.decisions[0] == snapshot
    assert unit.reverification_links
    link = unit.reverification_links[0]
    assert link["previous_task_id"] == first.task.id
    assert link["new_task_id"] == second.task.id
    assert link["previous_decision_id"] == first.decision.id
    assert first.task.status is ReviewTaskStatus.MORE_CONTEXT
