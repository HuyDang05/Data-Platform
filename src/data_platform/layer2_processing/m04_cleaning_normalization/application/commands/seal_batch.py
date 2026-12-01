"""Seal complete batch metadata and terminal checkpoint atomically."""

from dataclasses import replace
from uuid import UUID

from data_platform.layer2_processing.m04_cleaning_normalization.domain import SessionState, checksum
from data_platform.layer2_processing.m04_cleaning_normalization.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    CheckpointKind,
    NormalizationBatchReferenceV1,
    NormalizationCheckpointV1,
    OutputKind,
)

from ..models import SealResult


class SealBatch:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(
        self,
        *,
        organization_id: str,
        session_id: UUID,
        batch_id: UUID,
        checkpoint_id: UUID,
        output_kind: OutputKind,
        output_count: int,
        input_checksum: str,
        policy_binding_digest: str,
        root_material: object,
        status_payload: bytes,
    ) -> SealResult:
        root = checksum("L2-M04-BATCH-ROOT-V1", root_material)
        with self._uow_factory() as uow:
            session = uow.store.get_session(organization_id, session_id)
            if session is None:
                raise ValueError("normalization session not found")
            if session.state == SessionState.SUCCEEDED and session.output_id == root:
                return SealResult(session_id, batch_id, root, checkpoint_id, True)
            reference = NormalizationBatchReferenceV1(
                organization_id=organization_id,
                batch_id=batch_id,
                output_kind=output_kind,
                output_count=output_count,
                root_checksum=root,
                terminal_checkpoint_id=checkpoint_id,
            )
            checkpoint_data = dict(
                organization_id=organization_id,
                checkpoint_id=checkpoint_id,
                checkpoint_kind=CheckpointKind.TERMINAL,
                predecessor_checkpoint_id=session.checkpoint_id,
                input_checksum=input_checksum,
                policy_binding_digest=policy_binding_digest,
                revision=session.revision + 1,
                sealed_root=root,
            )
            checkpoint = NormalizationCheckpointV1.model_validate(
                {
                    **checkpoint_data,
                    "checkpoint_checksum": checksum("L2-M04-CHECKPOINT-V1", checkpoint_data),
                }
            )
            sealed = replace(
                session,
                state=SessionState.SUCCEEDED,
                checkpoint_id=checkpoint_id,
                output_id=root,
                revision=session.revision + 1,
            )
            uow.store.seal_batch(
                reference, checkpoint, sealed, status_payload, expected_revision=session.revision
            )
            uow.commit()
        return SealResult(session_id, batch_id, root, checkpoint_id)


__all__ = ["SealBatch"]
