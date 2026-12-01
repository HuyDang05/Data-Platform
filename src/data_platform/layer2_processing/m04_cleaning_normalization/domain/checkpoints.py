"""Checkpoint construction and monotonicity rules."""

from uuid import UUID

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    CheckpointKind,
    NormalizationCheckpointV1,
)

from .canonicalization import checksum


def checkpoint_checksum(checkpoint: NormalizationCheckpointV1) -> str:
    return checksum("L2-M04-CHECKPOINT-V1", checkpoint.model_dump(exclude={"checkpoint_checksum"}))


def record_checkpoint(
    *,
    organization_id: str,
    checkpoint_id: UUID,
    input_checksum: str,
    policy_binding_digest: str,
    revision: int,
    next_record_ordinal: int,
    last_unit_receipt_id: str,
    predecessor_checkpoint_id: UUID | None = None,
) -> NormalizationCheckpointV1:
    data = dict(
        organization_id=organization_id,
        checkpoint_id=checkpoint_id,
        checkpoint_kind=CheckpointKind.RECORD,
        predecessor_checkpoint_id=predecessor_checkpoint_id,
        input_checksum=input_checksum,
        policy_binding_digest=policy_binding_digest,
        revision=revision,
        next_record_ordinal=next_record_ordinal,
        last_unit_receipt_id=last_unit_receipt_id,
    )
    return NormalizationCheckpointV1.model_validate(
        {**data, "checkpoint_checksum": checksum("L2-M04-CHECKPOINT-V1", data)}
    )


def assert_successor(
    previous: NormalizationCheckpointV1, successor: NormalizationCheckpointV1
) -> None:
    if successor.organization_id != previous.organization_id:
        raise ValueError("checkpoint organization changed")
    if successor.predecessor_checkpoint_id != previous.checkpoint_id:
        raise ValueError("checkpoint predecessor mismatch")
    if successor.revision != previous.revision + 1:
        raise ValueError("checkpoint revision must advance by one")
    if successor.input_checksum != previous.input_checksum:
        raise ValueError("checkpoint input changed")
    if successor.policy_binding_digest != previous.policy_binding_digest:
        raise ValueError("checkpoint policy changed")


__all__ = ["assert_successor", "checkpoint_checksum", "record_checkpoint"]
