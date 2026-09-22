"""Fixture A APPROVE_WITH_EDITS: persist corrections; proposal row unchanged."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.errors import Layer1V6ErrorCode, ReviewContractError
from data_platform.layer1.contracts.v6.review import FieldCorrectionInput, SubmitDecisionRequest
from data_platform.layer1.domain.review_decision import ControlledVocabulary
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

PURPOSE_OLD = "Quản lý lương nhân viên"
PURPOSE_NEW = "Quản lý lương, phụ cấp và bảo hiểm xã hội của nhân viên"
PURPOSE_REASON = "Proposal ban đầu chưa mô tả phần phụ cấp và BHXH."


class _SnapshotRepo:
    def __init__(self, unit: _ReviewUnit) -> None:
        self.unit = unit

    @contextmanager
    def transaction(self) -> Iterator[_ReviewUnit]:
        tasks = dict(self.unit.review_tasks)
        decisions = list(self.unit.decisions)
        votes = list(self.unit.votes)
        verified = list(self.unit.verified)
        corrections = list(self.unit.corrections)
        eligibility = list(self.unit.eligibility)
        audits = list(self.unit.audits)
        outbox = list(self.unit.outbox)
        proposals = {key: dict(value) for key, value in self.unit.proposals.items()}
        try:
            yield self.unit
        except Exception:
            self.unit.review_tasks = tasks
            self.unit.decisions = decisions
            self.unit.votes = votes
            self.unit.verified = verified
            self.unit.corrections = corrections
            self.unit.eligibility = eligibility
            self.unit.audits = audits
            self.unit.outbox = outbox
            self.unit.proposals = proposals
            raise


def _context(actor: str = "steward-hr") -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id=actor,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
    )


def _seed(unit: _ReviewUnit, *, extra_claims: tuple[dict[str, object], ...] = ()) -> UUID:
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
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f006-edits-int-0001",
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
    unit.evidence.append({"claim_id": claim_id, "evidence_id": "dict-1", "evidence_kind": "RULE"})
    unit.proposals[task.classification_run_id] = {
        "proposal_id": task.proposal_id,
        "run_id": task.classification_run_id,
        "state": "PENDING_REVIEW",
        "summary_confidence": 0.78,
        "purpose": PURPOSE_OLD,
    }
    return task.id


def _submit() -> tuple[_ReviewUnit, UUID, SubmitReviewDecision, FileReviewerDirectory, FixedClock]:
    asset_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose", "email"))},
        _Source(SOURCE_ID),
    )
    task_id = _seed(unit)
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    submit = SubmitReviewDecision(
        _SnapshotRepo(unit), directory, clock, load_controlled_vocabulary()
    )
    return unit, claimed.id, submit, directory, clock


@pytest.mark.integration
def test_fixture_a_persists_corrections_and_leaves_proposal() -> None:
    unit, task_id, submit, _, _ = _submit()
    claimed = unit.load_review_task(TENANT, task_id)
    assert claimed is not None
    snapshot = dict(unit.proposals[claimed.classification_run_id])
    claim_id = UUID(str(unit.claims[0]["claim_id"]))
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
        expected_version=claimed.version,
        idempotency_key="edits-idem-0001",
        context=_context(),
    )
    assert result.created is True
    assert result.task.status is ReviewTaskStatus.APPROVED_WITH_EDITS
    assert unit.corrections
    assert unit.corrections[0]["old_value"] == PURPOSE_OLD
    assert unit.corrections[0]["new_value"] == PURPOSE_NEW
    assert unit.verified[0]["verified_value"] == PURPOSE_NEW
    assert unit.proposals[claimed.classification_run_id] == snapshot
    assert result.decision.proposal_unchanged is True


@pytest.mark.integration
def test_invalid_glossary_term_does_not_create_verified() -> None:
    asset_id = uuid4()
    domain_claim = {
        "claim_id": uuid4(),
        "claim_type": "DOMAIN",
        "proposed_value": "HR",
        "target_field_path": "domain",
        "term_id": "term.domain.hr",
    }
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose",))},
        _Source(SOURCE_ID),
    )
    task_id = _seed(unit, extra_claims=(domain_claim,))
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    submit = SubmitReviewDecision(
        _SnapshotRepo(unit), directory, clock, load_controlled_vocabulary()
    )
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
                        new_value="Unknown",
                        reason="Term không tồn tại",
                        controlled_ref="term.domain.does-not-exist",
                    ),
                ),
            ),
            expected_version=claimed.version,
            idempotency_key="edits-idem-0002",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.GLOSSARY_TERM_INVALID
    assert unit.verified == []
    assert unit.corrections == []
    assert unit.decisions == []


@pytest.mark.integration
def test_empty_vocabulary_rejects_controlled_edit() -> None:
    unit, task_id, _, directory, clock = _submit()
    claimed = unit.load_review_task(TENANT, task_id)
    assert claimed is not None
    empty = ControlledVocabulary(frozenset(), frozenset(), frozenset(), frozenset())
    submit = SubmitReviewDecision(_SnapshotRepo(unit), directory, clock, empty)
    domain_id = uuid4()
    unit.claims.append(
        {
            "claim_id": domain_id,
            "claim_type": "DOMAIN",
            "proposed_value": "HR",
            "target_field_path": "domain",
        }
    )
    with pytest.raises(ReviewContractError) as error:
        submit.execute(
            task_id,
            SubmitDecisionRequest(
                action="APPROVE_WITH_EDITS",
                reason="Sửa domain",
                corrections=(
                    FieldCorrectionInput(
                        claim_id=domain_id,
                        field_path="domain",
                        new_value="term.domain.hr",
                        reason="Không có snapshot",
                        controlled_ref="term.domain.hr",
                    ),
                ),
            ),
            expected_version=claimed.version,
            idempotency_key="edits-idem-0003",
            context=_context(),
        )
    assert error.value.code == Layer1V6ErrorCode.GLOSSARY_TERM_INVALID
