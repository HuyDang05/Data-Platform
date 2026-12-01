"""Atomic metadata/checkpoint/outbox commit orchestration."""

from data_platform.layer2_processing.m02_ingestion.domain import (
    BatchReceipt,
    Checkpoint,
    IngestionSession,
    RecordIndex,
)
from data_platform.layer2_processing.m02_ingestion.domain.drift import (
    DriftObservation,
)
from data_platform.layer2_processing.m02_ingestion.domain.observations import (
    ReadObservation,
)
from data_platform.layer2_processing.m02_ingestion.ports import UnitOfWorkFactory


class CommitBatch:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(
        self,
        session: IngestionSession,
        receipt: BatchReceipt,
        indexes: tuple[RecordIndex, ...],
        checkpoint: Checkpoint,
        read: ReadObservation,
        drift: tuple[DriftObservation, ...],
        status_payload: bytes,
    ) -> None:
        with self._uow_factory() as uow:
            uow.store.commit_batch(
                session,
                receipt,
                indexes,
                checkpoint,
                read,
                drift,
                status_payload,
                expected_revision=session.revision,
            )
            uow.commit()


__all__ = ["CommitBatch"]
