"""Bounded lease recovery use case."""

from datetime import datetime
from uuid import UUID

from data_platform.layer2.processing_workflow.ports import UnitOfWorkFactory


class RecoverLeases:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, organization_id: str, run_id: UUID, *, now: datetime) -> int:
        recovered = 0
        with self._uow_factory() as uow:
            for step in uow.store.list_steps(organization_id, run_id):
                if (
                    step.state in {"DISPATCHED", "RUNNING"}
                    and step.lease_expires_at is not None
                    and step.lease_expires_at <= now
                ):
                    changed = step.transition("RETRY_WAIT", expected_revision=step.revision)
                    uow.store.save_step(organization_id, changed, expected_revision=step.revision)
                    recovered += 1
            uow.commit()
        return recovered


__all__ = ["RecoverLeases"]
