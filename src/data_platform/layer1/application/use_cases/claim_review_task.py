"""Claim a review task with optimistic locking."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.reviewer_directory import ReviewerDirectory
from data_platform.layer1.application.use_cases.list_review_queue import reviewer_profile
from data_platform.layer1.contracts.errors import (
    Layer1V6ErrorCode,
    ResourceNotFoundError,
    ReviewContractError,
)
from data_platform.layer1.domain.eligibility import (
    EligibilityError,
    assert_can_claim,
    assert_can_decide,
    must_release_lost_rights,
)
from data_platform.layer1.domain.review_states import assert_expected_version, is_terminal
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock


def raise_eligibility(error: EligibilityError) -> None:
    if error.code == "NOT_FOUND":
        raise ResourceNotFoundError(error.message) from error
    raise ReviewContractError(Layer1V6ErrorCode(error.code), error.message) from error


class ClaimReviewTask:
    def __init__(
        self,
        repository: CatalogRepository,
        directory: ReviewerDirectory,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._directory = directory
        self._clock = clock

    def execute(
        self, task_id: UUID, *, expected_version: int, context: AccessContext
    ) -> ReviewTask:
        reviewer = reviewer_profile(self._directory, context.actor_id)
        now = self._clock.now()
        with self._repository.transaction() as unit:
            task = unit.load_review_task(context.tenant_id, task_id)
            if task is None:
                raise ResourceNotFoundError("Review task was not found")
            try:
                assert_can_claim(task, reviewer, context.tenant_id)
            except EligibilityError as error:
                raise_eligibility(error)
            try:
                assert_expected_version(task.version, expected_version)
            except ValueError as error:
                raise ReviewContractError(
                    Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT,
                    "Review task version does not match",
                ) from error
            if is_terminal(task.status):
                raise ReviewContractError(
                    Layer1V6ErrorCode.REVIEW_TASK_NOT_DECIDABLE,
                    "Review task is not decidable",
                )
            claimed = task.apply_claim(context.actor_id, now=now)
            stored = unit.persist_review_task(claimed, expected_version=expected_version)
            if stored.version != task.version:
                unit.insert_review_assignment(
                    tenant_id=stored.tenant_id,
                    task_id=stored.id,
                    actor_id=context.actor_id,
                    from_actor_id=task.claimed_by,
                    to_actor_id=context.actor_id,
                    action="CLAIM",
                    reason=None,
                    task_version_after=stored.version,
                    occurred_at=now,
                )
                unit.append_review_outbox(
                    event_type="review.claimed",
                    tenant_id=stored.tenant_id,
                    review_task_id=stored.id,
                    task_version=stored.version,
                    payload=_claimed_payload(stored, context.actor_id, now),
                    correlation_id=context.correlation_id,
                    causation_id=stored.id,
                    occurred_at=now,
                )
            return stored

    def release_if_ineligible(
        self, task_id: UUID, *, context: AccessContext
    ) -> ReviewTask:
        reviewer = reviewer_profile(self._directory, context.actor_id)
        now = self._clock.now()
        with self._repository.transaction() as unit:
            task = unit.load_review_task(context.tenant_id, task_id)
            if task is None:
                raise ResourceNotFoundError("Review task was not found")
            if not must_release_lost_rights(task, reviewer, context.tenant_id):
                try:
                    assert_can_decide(task, reviewer, context.tenant_id)
                except EligibilityError as error:
                    raise_eligibility(error)
                return task
            released = task.apply_release()
            stored = unit.persist_review_task(released, expected_version=task.version)
            unit.insert_review_assignment(
                tenant_id=stored.tenant_id,
                task_id=stored.id,
                actor_id=context.actor_id,
                from_actor_id=task.claimed_by,
                to_actor_id=None,
                action="RELEASE",
                reason="lost_eligibility",
                task_version_after=stored.version,
                occurred_at=now,
            )
            return stored


def _claimed_payload(task: ReviewTask, actor_id: str, occurred_at: datetime) -> dict[str, object]:
    occurred = occurred_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return {
        "schema_version": "6.0",
        "producer": "data-platform-api",
        "event_id": str(uuid4()),
        "event_type": "review.claimed",
        "tenant_id": task.tenant_id,
        "review_task_id": str(task.id),
        "task_version": task.version,
        "occurred_at": occurred,
        "correlation_id": str(task.correlation_id),
        "causation_id": None if task.causation_id is None else str(task.causation_id),
        "actor_id": actor_id,
        "claimed_by": actor_id,
    }
