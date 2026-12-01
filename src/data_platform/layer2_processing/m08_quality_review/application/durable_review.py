"""Short-transaction durable review service over M08-owned persistence."""

from collections.abc import Callable

from data_platform.layer2_processing.m08_quality_review.application.commands.manage_review_lease import (
    claim,
    release,
    renew,
)
from data_platform.layer2_processing.m08_quality_review.application.commands.submit_review_decision import (
    submit,
)
from data_platform.layer2_processing.m08_quality_review.domain.decisions import (
    ReviewDecision,
    reuse_duplicate,
)
from data_platform.layer2_processing.m08_quality_review.domain.effects import OutcomeEffect
from data_platform.layer2_processing.m08_quality_review.domain.errors import ConflictError
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask
from data_platform.layer2_processing.m08_quality_review.domain.rework import ReworkLineage
from data_platform.layer2_processing.m08_quality_review.ports.persistence import (
    OutboxRecord,
    UnitOfWork,
)
from data_platform.layer2_processing.m08_quality_review.public.v2 import ReviewOutcomeV2

UnitOfWorkFactory = Callable[[], UnitOfWork]


class DurableReviewService:
    """Persist task/decision/effect/outbox atomically without holding a transaction over I/O."""

    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def create_task(self, organization_id: str, task: ReviewTask) -> ReviewTask:
        with self._uow_factory() as uow:
            uow.quality_review.save_task(organization_id, task)
            uow.commit()
            return task

    def get_task(self, organization_id: str, task_id: str) -> ReviewTask | None:
        with self._uow_factory() as uow:
            return uow.quality_review.get_task(organization_id, task_id)

    def claim(
        self,
        organization_id: str,
        task_id: str,
        claimant: str,
        lease_id: str,
        expected_version: int,
    ) -> ReviewTask:
        with self._uow_factory() as uow:
            task = uow.quality_review.get_task(organization_id, task_id)
            if task is None:
                raise KeyError(task_id)
            claimed = claim(task, claimant, lease_id, uow.db_now(), expected_version)
            uow.quality_review.save_task(
                organization_id, claimed, expected_version=expected_version
            )
            uow.commit()
            return claimed

    def renew(
        self,
        organization_id: str,
        task_id: str,
        claimant: str,
        lease_id: str,
        expected_version: int,
    ) -> ReviewTask:
        with self._uow_factory() as uow:
            task = uow.quality_review.get_task(organization_id, task_id)
            if task is None:
                raise KeyError(task_id)
            renewed = renew(task, claimant, lease_id, uow.db_now(), expected_version)
            uow.quality_review.save_task(
                organization_id, renewed, expected_version=expected_version
            )
            uow.commit()
            return renewed

    def release(
        self,
        organization_id: str,
        task_id: str,
        claimant: str,
        lease_id: str,
        expected_version: int,
    ) -> ReviewTask:
        with self._uow_factory() as uow:
            task = uow.quality_review.get_task(organization_id, task_id)
            if task is None:
                raise KeyError(task_id)
            opened = release(task, claimant, lease_id, expected_version)
            uow.quality_review.save_task(organization_id, opened, expected_version=expected_version)
            uow.commit()
            return opened

    def submit_decision(
        self,
        organization_id: str,
        *,
        task_id: str,
        decision: ReviewDecision,
        claimant: str,
        lease_id: str,
        expected_version: int,
        expected_target_version: int,
        expected_generation: int,
        input_binding_hash: str,
        outcome: ReviewOutcomeV2 | None = None,
    ) -> tuple[ReviewTask, ReviewDecision, OutcomeEffect]:
        if decision.task_id != task_id:
            raise ConflictError("decision task binding conflict")
        with self._uow_factory() as uow:
            task = uow.quality_review.get_task(organization_id, task_id)
            if task is None:
                raise KeyError(task_id)
            existing = uow.quality_review.get_decision(organization_id, decision.decision_id)
            if existing is not None:
                reused = reuse_duplicate(existing, decision.request_hash)
                effect = uow.quality_review.get_effect(organization_id, existing.decision_id)
                if effect is None:
                    raise ConflictError("decision exists without owner effect")
                return task, reused, effect
            accepted = uow.messaging.add_inbox(
                organization_id, decision.decision_id, decision.request_hash
            )
            if not accepted:
                raise ConflictError("inbox accepted without durable decision")
            if decision.action in {"EDIT", "REWORK"}:
                root_target_id = task.root_target_id or task.target_id
                prior_lineage = uow.quality_review.get_rework_lineage(
                    organization_id, root_target_id
                )
                lineage = prior_lineage or ReworkLineage(root_target_id)
                advanced = lineage.consume(decision.action, decision.action == "EDIT")
                uow.quality_review.save_rework_lineage(
                    organization_id,
                    advanced,
                    expected_cycles=(
                        None if prior_lineage is None else prior_lineage.content_cycles
                    ),
                )
            terminal, stored_decision, effect = submit(
                task=task,
                decision=decision,
                claimant=claimant,
                lease_id=lease_id,
                now=uow.db_now(),
                expected_version=expected_version,
                expected_target_version=expected_target_version,
                expected_generation=expected_generation,
                existing=None,
                input_binding_hash=input_binding_hash,
            )
            uow.quality_review.save_task(
                organization_id, terminal, expected_version=expected_version
            )
            uow.quality_review.add_decision(organization_id, stored_decision)
            uow.quality_review.save_effect(organization_id, effect)
            uow.messaging.add_outbox(
                organization_id,
                OutboxRecord(
                    event_id=stored_decision.decision_id,
                    aggregate_id=task_id,
                    event_type="layer2.review.outcome.accepted.v2",
                    payload_ref=f"review-outcome://{stored_decision.decision_id}",
                    payload=None if outcome is None else outcome.model_dump(mode="json"),
                ),
            )
            uow.commit()
            return terminal, stored_decision, effect


__all__ = ["DurableReviewService", "UnitOfWorkFactory"]
