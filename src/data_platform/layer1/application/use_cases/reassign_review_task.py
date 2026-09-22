"""Reassign a non-terminal review task with a required reason."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.reviewer_directory import ReviewerDirectory
from data_platform.layer1.application.use_cases.claim_review_task import raise_eligibility
from data_platform.layer1.application.use_cases.list_review_queue import reviewer_profile
from data_platform.layer1.contracts.errors import (
    Layer1V6ErrorCode,
    ResourceNotFoundError,
    ReviewContractError,
)
from data_platform.layer1.contracts.v6.review import ReassignRequest
from data_platform.layer1.domain.eligibility import EligibilityError, assert_can_reassign
from data_platform.layer1.domain.review_states import assert_expected_version, is_terminal
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock


class ReassignReviewTask:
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
        self,
        task_id: UUID,
        body: ReassignRequest,
        *,
        expected_version: int,
        context: AccessContext,
    ) -> ReviewTask:
        actor = reviewer_profile(self._directory, context.actor_id)
        target = reviewer_profile(self._directory, body.to_actor_id)
        now = self._clock.now()
        with self._repository.transaction() as unit:
            task = unit.load_review_task(context.tenant_id, task_id)
            if task is None:
                raise ResourceNotFoundError("Review task was not found")
            try:
                assert_can_reassign(
                    task,
                    actor,
                    target,
                    context.tenant_id,
                    reason=body.reason,
                )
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
            reassigned = task.apply_reassign(body.to_actor_id, now=now)
            stored = unit.persist_review_task(reassigned, expected_version=expected_version)
            unit.insert_review_assignment(
                tenant_id=stored.tenant_id,
                task_id=stored.id,
                actor_id=context.actor_id,
                from_actor_id=task.claimed_by,
                to_actor_id=body.to_actor_id,
                action="REASSIGN",
                reason=body.reason,
                task_version_after=stored.version,
                occurred_at=now,
            )
            unit.append_review_outbox(
                event_type="review.reassigned",
                tenant_id=stored.tenant_id,
                review_task_id=stored.id,
                task_version=stored.version,
                payload=_reassigned_payload(
                    stored, context.actor_id, task.claimed_by, body, now
                ),
                correlation_id=context.correlation_id,
                causation_id=stored.id,
                occurred_at=now,
            )
            return stored


def _reassigned_payload(
    task: ReviewTask,
    actor_id: str,
    from_actor_id: str | None,
    body: ReassignRequest,
    occurred_at: datetime,
) -> dict[str, object]:
    occurred = occurred_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return {
        "schema_version": "6.0",
        "producer": "data-platform-api",
        "event_id": str(uuid4()),
        "event_type": "review.reassigned",
        "tenant_id": task.tenant_id,
        "review_task_id": str(task.id),
        "task_version": task.version,
        "occurred_at": occurred,
        "correlation_id": str(task.correlation_id),
        "causation_id": None if task.causation_id is None else str(task.causation_id),
        "actor_id": actor_id,
        "from_actor_id": from_actor_id,
        "to_actor_id": body.to_actor_id,
        "reason": body.reason,
    }
