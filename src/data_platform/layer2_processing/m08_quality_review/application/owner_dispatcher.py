"""Dispatch durable review outcomes and reconcile exact owner receipts."""

from collections.abc import Callable

from data_platform.layer2_processing.m08_quality_review.application.commands.reevaluate_successor import (
    close_owner_dependency,
)
from data_platform.layer2_processing.m08_quality_review.domain.effects import OwnerReceipt
from data_platform.layer2_processing.m08_quality_review.ports.owners import OwnerReviewPort
from data_platform.layer2_processing.m08_quality_review.ports.persistence import UnitOfWork
from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    AppliedReviewReceiptV2,
    ReviewOutcomeV2,
)

UnitOfWorkFactory = Callable[[], UnitOfWork]


class OwnerOutcomeDispatcher:
    """Keep owner I/O outside M08 transactions and commit receipts exactly once."""

    def __init__(self, uow_factory: UnitOfWorkFactory, owners: OwnerReviewPort) -> None:
        self._uow_factory = uow_factory
        self._owners = owners

    @staticmethod
    def _domain_receipt(receipt: AppliedReviewReceiptV2) -> OwnerReceipt:
        result = receipt.new_target_ref or receipt.rejection_ref
        return OwnerReceipt(
            outcome_id=receipt.outcome_id,
            old_target_id=receipt.old_target_ref.id,
            result_id=None if result is None else result.id,
            input_binding_hash=receipt.input_binding_hash,
            result_checksum=receipt.result_checksum,
            application_state=receipt.application_state,
        )

    def dispatch_pending(self, organization_id: str, *, limit: int = 100) -> int:
        with self._uow_factory() as uow:
            records = uow.messaging.list_pending(organization_id, limit=min(limit, 100))
        completed = 0
        for record in records:
            if record.event_type != "layer2.review.outcome.accepted.v2" or record.payload is None:
                continue
            outcome = ReviewOutcomeV2.model_validate(record.payload)
            self._owners.dispatch_outcome(outcome)
            receipt = self._owners.get_applied_receipt(organization_id, outcome.outcome_id)
            if receipt is None:
                continue
            with self._uow_factory() as uow:
                effect = uow.quality_review.get_effect(organization_id, outcome.outcome_id)
                if effect is None:
                    raise RuntimeError("owner receipt has no durable M08 effect")
                reconciled = effect.reconcile(self._domain_receipt(receipt))
                uow.quality_review.save_effect(organization_id, reconciled)
                wait_set = uow.quality_review.get_wait_set(organization_id, record.aggregate_id)
                if wait_set is not None:
                    closed = close_owner_dependency(
                        wait_set, record.aggregate_id, outcome.outcome_id
                    )
                    uow.quality_review.save_wait_set(
                        organization_id, closed, expected_version=wait_set.version
                    )
                uow.messaging.mark_published(organization_id, record.event_id)
                uow.commit()
            completed += 1
        return completed

    def reconcile_lost_receipt(self, organization_id: str, outcome_id: str) -> bool:
        receipt = self._owners.get_applied_receipt(organization_id, outcome_id)
        if receipt is None:
            return False
        with self._uow_factory() as uow:
            effect = uow.quality_review.get_effect(organization_id, outcome_id)
            if effect is None:
                raise KeyError(outcome_id)
            uow.quality_review.save_effect(
                organization_id, effect.reconcile(self._domain_receipt(receipt))
            )
            uow.messaging.mark_published(organization_id, outcome_id)
            uow.commit()
        return True


__all__ = ["OwnerOutcomeDispatcher"]
