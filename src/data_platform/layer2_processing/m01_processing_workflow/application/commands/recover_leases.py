"""Bounded lease recovery use case."""

from dataclasses import replace
from datetime import datetime
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.ports import UnitOfWorkFactory


class RecoverLeases:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, organization_id: str, run_id: UUID, *, now: datetime) -> int:
        recovered = 0
        with self._uow_factory() as uow:
            run = uow.store.get_run(organization_id, run_id)
            if run is None:
                return 0
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                return 0
            for step in uow.store.list_steps(organization_id, run_id):
                if (
                    step.state in {"DISPATCHED", "RUNNING"}
                    and step.lease_expires_at is not None
                    and step.lease_expires_at <= now
                ):
                    target = (
                        "FAILED" if step.attempt >= snapshot.max_attempts_per_step else "RETRY_WAIT"
                    )
                    changed = step.transition(target, expected_revision=step.revision)
                    if target == "FAILED":
                        changed = replace(
                            changed,
                            terminal_reason_code="L2-M01-ATTEMPT-BUDGET-EXHAUSTED",
                        )
                    changed = replace(changed, lease_owner=None, lease_expires_at=None)
                    uow.store.save_step(organization_id, changed, expected_revision=step.revision)
                    recovered += 1
            uow.commit()
        return recovered


__all__ = ["RecoverLeases"]
