"""Operator-authorized removal of an entire processing lineage."""

from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.ports.persistence import (
    UnitOfWorkFactory,
)


class DeleteProcess:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, organization_id: str, run_id: UUID) -> tuple[UUID, int]:
        with self._uow_factory() as uow:
            run = uow.store.get_run(organization_id, run_id)
            if run is None:
                raise KeyError(run_id)
            deleted_attempts = uow.store.delete_lineage(organization_id, run.root_run_id)
            uow.commit()
            return run.root_run_id, deleted_attempts


__all__ = ["DeleteProcess"]
