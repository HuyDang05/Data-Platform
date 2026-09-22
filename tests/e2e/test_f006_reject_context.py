"""E2E US6 Fixture D/E AC-030-AC-034: reject, more-context, no F004/F005, re-review."""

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
REJECT_REASON = (
    "Evidence không đủ và đề xuất Domain Sales không khớp ngữ cảnh reviewer."
)
GAP = "ContextPackage rỗng; cần Data Dictionary hoặc SRS."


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


def _context() -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id="steward-hr",
        correlation_id=CORRELATION,
    )


def _prepare(*, idempotency: str) -> tuple[_SpyUnit, UUID]:
    asset_id = uuid4()
    unit = _SpyUnit(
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
        idempotency_key=idempotency,
        created_at=NOW,
    )
    unit.insert_review_task(task)
    unit.claims.append(
        {
            "claim_id": uuid4(),
            "claim_type": "DOMAIN",
            "proposed_value": "Sales",
            "target_field_path": "domain",
        }
    )
    unit.proposals[task.classification_run_id] = {
        "proposal_id": task.proposal_id,
        "run_id": task.classification_run_id,
        "state": "PENDING_REVIEW",
        "route_recommendation": "PENDING_REVIEW",
        "route_reason_code": "BELOW_PROVISIONAL",
    }
    return unit, task.id


def _claim_submit(unit: _SpyUnit, task_id: UUID) -> tuple[SubmitReviewDecision, int]:
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    return SubmitReviewDecision(_Repo(unit), directory, clock), claimed.version


def test_ac030_reject_stores_decision_without_verified() -> None:
    unit, task_id = _prepare(idempotency="f006-e2e-reject-0001")
    submit, version = _claim_submit(unit, task_id)
    result = submit.execute(
        task_id,
        SubmitDecisionRequest(action="REJECT", reason=REJECT_REASON),
        expected_version=version,
        idempotency_key="e2e-reject-0001",
        context=_context(),
    )
    assert result.task.status is ReviewTaskStatus.REJECTED
    assert unit.verified == []
    assert unit.eligibility == []
    assert unit.audits
    assert unit.outbox[-1]["event_type"] == "review.decided"
    payload = unit.outbox[-1]["payload"]
    assert isinstance(payload, dict)
    assert payload["publish_eligible"] is False
    assert payload["action"] == "REJECT"


def test_ac031_reject_without_reason_is_rejected() -> None:
    unit, task_id = _prepare(idempotency="f006-e2e-reject-0002")
    submit, version = _claim_submit(unit, task_id)
    with pytest.raises(ReviewContractError) as error:
        submit.execute(
            task_id,
            SubmitDecisionRequest(action="REJECT", reason=None),
            expected_version=version,
            idempotency_key="e2e-reject-0002",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.REASON_REQUIRED
    assert unit.verified == []
    assert unit.decisions == []


def test_ac032_more_context_emits_context_requested() -> None:
    unit, task_id = _prepare(idempotency="f006-e2e-ctx-0001")
    submit, version = _claim_submit(unit, task_id)
    result = submit.execute(
        task_id,
        SubmitDecisionRequest(
            action="REQUEST_MORE_CONTEXT",
            reason="Thiếu evidence",
            missing_information=GAP,
        ),
        expected_version=version,
        idempotency_key="e2e-ctx-0001",
        context=_context(),
    )
    assert result.task.status is ReviewTaskStatus.MORE_CONTEXT
    assert unit.outbox[-1]["event_type"] == "review.context_requested"
    payload = unit.outbox[-1]["payload"]
    assert isinstance(payload, dict)
    assert payload["missing_information"] == GAP


def test_ac033_more_context_does_not_invoke_f004_or_f005() -> None:
    unit, task_id = _prepare(idempotency="f006-e2e-ctx-0002")
    submit, version = _claim_submit(unit, task_id)
    submit.execute(
        task_id,
        SubmitDecisionRequest(
            action="REQUEST_MORE_CONTEXT",
            reason="Thiếu evidence",
            missing_information=GAP,
        ),
        expected_version=version,
        idempotency_key="e2e-ctx-0002",
        context=_context(),
    )
    assert unit.retrieve_calls == 0
    assert unit.classify_calls == 0


def test_ac034_new_proposal_creates_linked_task_without_overwriting_decision() -> None:
    unit, task_id = _prepare(idempotency="f006-e2e-ctx-0003")
    submit, version = _claim_submit(unit, task_id)
    first = submit.execute(
        task_id,
        SubmitDecisionRequest(
            action="REQUEST_MORE_CONTEXT",
            reason="Thiếu evidence",
            missing_information=GAP,
        ),
        expected_version=version,
        idempotency_key="e2e-ctx-0003",
        context=_context(),
    )
    snapshot = dict(unit.decisions[0])
    asset_id = first.task.asset_id
    run = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f006-e2e-rereview-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="9" * 64,
    )
    succeeded = replace(run, stage=ClassificationStage.SUCCEEDED)
    unit.classifications[succeeded.id] = succeeded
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
        idempotency_key="f006-e2e-rereview-ingest-0001",
        correlation_id=CORRELATION,
    )
    assert second is not None and second.created is True
    assert second.task.status is ReviewTaskStatus.PENDING
    assert unit.decisions[0] == snapshot
    assert unit.reverification_links[0]["previous_task_id"] == first.task.id
    assert unit.reverification_links[0]["new_task_id"] == second.task.id
