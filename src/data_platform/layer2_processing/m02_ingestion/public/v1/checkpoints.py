"""Public immutable ingestion checkpoint contract."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import utc


class IngestionCheckpointV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    checkpoint_reference_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    session_id: UUID
    run_id: UUID
    step_run_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    asset_id: str = Field(min_length=1, max_length=128)
    sequence: int = Field(ge=1)
    prior_checkpoint_reference_id: UUID | None
    opaque_cursor: str | None = Field(max_length=4096)
    cursor_digest: Sha256
    binding_digest: Sha256
    batch_reference_id: UUID
    read_policy_version: str = Field(min_length=1, max_length=64)
    ordering_version: str = Field(min_length=1, max_length=64)
    is_terminal: bool
    committed_at: datetime
    checksum_sha256: Sha256

    _committed = field_validator("committed_at")(utc)

    @model_validator(mode="after")
    def cursor_matches_terminal(self) -> IngestionCheckpointV1:
        if self.is_terminal == (self.opaque_cursor is not None):
            raise ValueError("terminal checkpoint must omit cursor; non-terminal must carry one")
        return self

    def follows(self, prior: IngestionCheckpointV1) -> bool:
        return (
            self.organization_id == prior.organization_id
            and self.session_id == prior.session_id
            and self.binding_digest == prior.binding_digest
            and self.sequence == prior.sequence + 1
            and self.prior_checkpoint_reference_id == prior.checkpoint_reference_id
        )


__all__ = ["IngestionCheckpointV1"]
