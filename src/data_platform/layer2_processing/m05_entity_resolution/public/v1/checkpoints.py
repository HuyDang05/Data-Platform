"""Immutable L2-M05 checkpoint contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


class ResolutionCheckpointKind(StrEnum):
    WORK_MANIFEST = "WORK_MANIFEST"
    CANDIDATE = "CANDIDATE"
    DECISION = "DECISION"
    TRANSITION = "TRANSITION"
    TERMINAL = "TERMINAL"


class EntityResolutionCheckpointV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_RESOLUTION_CHECKPOINT"] = "ENTITY_RESOLUTION_CHECKPOINT"
    organization_id: str = Field(min_length=1, max_length=64)
    checkpoint_id: str = Field(min_length=1, max_length=512)
    checkpoint_kind: ResolutionCheckpointKind
    input_root: Sha256
    policy_root: Sha256
    review_binding_root: Sha256
    work_manifest_root: Sha256
    revision: int = Field(ge=0)
    next_ordinal: int | None = Field(default=None, ge=0)
    last_receipt_id: Sha256 | None = None
    sealed_root: Sha256 | None = None
    predecessor_checkpoint_id: str | None = Field(default=None, max_length=512)
    checkpoint_checksum: Sha256

    @model_validator(mode="after")
    def exact_position(self) -> "EntityResolutionCheckpointV1":
        if self.checkpoint_kind == ResolutionCheckpointKind.TERMINAL:
            if self.sealed_root is None or self.next_ordinal is not None:
                raise ValueError("terminal checkpoint requires sealed root only")
        elif self.next_ordinal is None or self.sealed_root is not None:
            raise ValueError("working checkpoint requires next ordinal and forbids sealed root")
        return self


__all__ = ["EntityResolutionCheckpointV1", "ResolutionCheckpointKind"]
