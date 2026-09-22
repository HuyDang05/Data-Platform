"""E2E US2 AC-007-AC-013: queue visibility, claim, race, lost rights, reassign."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.reviewer_directory import ReviewerRecord
from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.list_review_queue import (
    ListReviewQueue,
    reviewer_profile,
)
from data_platform.layer1.application.use_cases.reassign_review_task import ReassignReviewTask
from data_platform.layer1.contracts.errors import ReviewContractError
from data_platform.layer1.contracts.v6.review import ReassignRequest
from data_platform.layer1.domain.eligibility import EligibilityError, assert_can_reassign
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


class _ToggleDirectory:
    def __init__(self) -> None:
        self._inner = FileReviewerDirectory()
        self.inactive: set[str] = set()

    def get_reviewer(self, actor_id: str) -> ReviewerRecord | None:
        record = self._inner.get_reviewer(actor_id)
        if record is None or actor_id not in self.inactive:
            return record
        return ReviewerRecord(
            actor_id=record.actor_id,
            roles=record.roles,
            domains=record.domains,
            active=False,
            can_reassign=record.can_reassign,
        )


def _unit() -> _ReviewUnit:
    asset_id = uuid4()
    return _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("email",))},
        _Source(SOURCE_ID),
    )


def _context(actor: str) -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id=actor,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
    )


def _hr_task(unit: _ReviewUnit) -> UUID:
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
        asset_id=uuid4(),
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="e" * 64,
        evidence_fingerprint="f" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f006-e2e-queue-0001",
        created_at=NOW,
    )
    unit.insert_review_task(task)
    return task.id


@pytest.mark.e2e
def test_ac007_hr_queue_hides_other_domain() -> None:
    unit = _unit()
    _hr_task(unit)
    listing = ListReviewQueue(_Repo(unit), FileReviewerDirectory())
    visible = listing.execute(_context("steward-hr"))
    hidden = listing.execute(_context("steward-crm"))
    assert len(visible) == 1
    assert visible[0].required_domain == "HR"
    assert hidden == ()


@pytest.mark.e2e
def test_ac008_claim_records_actor_version_and_audit() -> None:
    unit = _unit()
    task_id = _hr_task(unit)
    claimed = ClaimReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task_id, expected_version=1, context=_context("steward-hr")
    )
    assert claimed.claimed_by == "steward-hr"
    assert claimed.claimed_at == NOW
    assert claimed.version == 2
    assert claimed.status is ReviewTaskStatus.CLAIMED
    assert any(item["action"] == "CLAIM" for item in unit.assignments)
    assert any(item["event_type"] == "review.claimed" for item in unit.outbox)


@pytest.mark.e2e
def test_ac009_out_of_domain_claim_is_denied() -> None:
    unit = _unit()
    task_id = _hr_task(unit)
    with pytest.raises(ReviewContractError) as denied:
        ClaimReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
            task_id, expected_version=1, context=_context("steward-crm")
        )
    assert denied.value.code == "REVIEW_SCOPE_DENIED"


@pytest.mark.e2e
def test_ac010_second_claim_same_version_conflicts() -> None:
    unit = _unit()
    task_id = _hr_task(unit)
    claim = ClaimReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW))
    claim.execute(task_id, expected_version=1, context=_context("steward-hr"))
    with pytest.raises(ReviewContractError) as conflict:
        claim.execute(task_id, expected_version=1, context=_context("steward-b"))
    assert conflict.value.code == "REVIEW_VERSION_CONFLICT"


@pytest.mark.e2e
def test_ac011_lost_rights_releases_claim_without_auto_approve() -> None:
    unit = _unit()
    task_id = _hr_task(unit)
    directory = _ToggleDirectory()
    claim = ClaimReviewTask(_Repo(unit), directory, FixedClock(NOW))
    claim.execute(task_id, expected_version=1, context=_context("steward-hr"))
    directory.inactive.add("steward-hr")
    released = claim.release_if_ineligible(task_id, context=_context("steward-hr"))
    assert released.status is ReviewTaskStatus.PENDING
    assert released.claimed_by is None
    assert released.status is not ReviewTaskStatus.APPROVED
    assert any(item.get("reason") == "lost_eligibility" for item in unit.assignments)


@pytest.mark.e2e
def test_ac012_reassign_without_reason_rejected() -> None:
    unit = _unit()
    task_id = _hr_task(unit)
    directory = FileReviewerDirectory()
    task = unit.load_review_task(TENANT, task_id)
    assert task is not None
    with pytest.raises(EligibilityError, match="REASON_REQUIRED"):
        assert_can_reassign(
            task,
            reviewer_profile(directory, "admin-platform"),
            reviewer_profile(directory, "steward-b"),
            TENANT,
            reason="",
        )


@pytest.mark.e2e
def test_ac013_valid_reassign_keeps_history() -> None:
    unit = _unit()
    task_id = _hr_task(unit)
    fingerprint = next(iter(unit.review_tasks.values())).input_fingerprint
    proposal_id = next(iter(unit.review_tasks.values())).proposal_id
    ClaimReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task_id, expected_version=1, context=_context("steward-hr")
    )
    stored = ReassignReviewTask(_Repo(unit), FileReviewerDirectory(), FixedClock(NOW)).execute(
        task_id,
        ReassignRequest(to_actor_id="steward-b", reason="shift coverage"),
        expected_version=2,
        context=_context("admin-platform"),
    )
    assert stored.claimed_by == "steward-b"
    assert stored.input_fingerprint == fingerprint
    assert stored.proposal_id == proposal_id
    actions = [item["action"] for item in unit.assignments]
    assert "CLAIM" in actions
    assert "REASSIGN" in actions
    assert any(item["event_type"] == "review.reassigned" for item in unit.outbox)
