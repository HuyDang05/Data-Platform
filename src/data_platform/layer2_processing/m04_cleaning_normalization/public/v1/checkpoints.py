"""Immutable normalization checkpoint contracts."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


class CheckpointKind(StrEnum):
    RECORD = "RECORD"
    DOCUMENT = "DOCUMENT"
    TERMINAL = "TERMINAL"


class NormalizationCheckpointV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["NORMALIZATION_CHECKPOINT"] = "NORMALIZATION_CHECKPOINT"
    organization_id: str = Field(min_length=1, max_length=64)
    checkpoint_id: UUID
    checkpoint_kind: CheckpointKind
    predecessor_checkpoint_id: UUID | None = None
    input_checksum: Sha256
    policy_binding_digest: Sha256
    revision: int = Field(ge=0)
    next_record_ordinal: int | None = Field(default=None, ge=0)
    upstream_cursor_digest: Sha256 | None = None
    next_reading_order: int | None = Field(default=None, ge=1)
    last_unit_receipt_id: Sha256 | None = None
    sealed_root: Sha256 | None = None
    checkpoint_checksum: Sha256

    @model_validator(mode="after")
    def position_matches_kind(self) -> "NormalizationCheckpointV1":
        if self.checkpoint_kind == CheckpointKind.RECORD:
            if self.next_record_ordinal is None:
                raise ValueError("record checkpoint requires next ordinal")
        elif self.checkpoint_kind == CheckpointKind.DOCUMENT:
            if self.upstream_cursor_digest is None or self.next_reading_order is None:
                raise ValueError("document checkpoint requires cursor and reading order")
        elif self.sealed_root is None:
            raise ValueError("terminal checkpoint requires sealed root")
        return self


__all__ = ["CheckpointKind", "NormalizationCheckpointV1"]
