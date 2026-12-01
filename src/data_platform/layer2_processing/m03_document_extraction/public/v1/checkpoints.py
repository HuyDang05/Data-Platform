"""Immutable extraction checkpoint contract."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import utc


class MaterializingPositionV1(StrictContract):
    kind: Literal["RAW_BYTES"] = "RAW_BYTES"
    next_byte_offset: int = Field(ge=0, le=100 * 1024 * 1024)


class PdfPositionV1(StrictContract):
    kind: Literal["PDF"] = "PDF"
    next_page: int = Field(ge=1, le=10_001)
    next_block: int = Field(ge=1)


class DocxPositionV1(StrictContract):
    kind: Literal["DOCX"] = "DOCX"
    next_part: Literal["word/document.xml"] = "word/document.xml"
    next_block: int = Field(ge=1, le=1_000_001)


class TxtPositionV1(StrictContract):
    kind: Literal["TXT"] = "TXT"
    next_byte_offset: int = Field(ge=0, le=100 * 1024 * 1024)
    next_block: int = Field(ge=1, le=1_000_001)
    next_line: int = Field(ge=1)


class TerminalPositionV1(StrictContract):
    kind: Literal["EOF"] = "EOF"


CheckpointPositionV1 = Annotated[
    MaterializingPositionV1 | PdfPositionV1 | DocxPositionV1 | TxtPositionV1 | TerminalPositionV1,
    Field(discriminator="kind"),
]


class ExtractionCheckpointV1(StrictContract):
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
    source_binding_digest: Sha256
    raw_file_identity_digest: Sha256 | None
    parser_policy_digest: Sha256 | None
    phase: Literal["MATERIALIZING", "PARSING", "TERMINAL"]
    next_position: CheckpointPositionV1
    unit_batch_id: Sha256 | None
    is_terminal: bool
    committed_at: datetime
    checksum_sha256: Sha256

    @field_validator("committed_at")
    @classmethod
    def committed_is_aware(cls, value: datetime) -> datetime:
        return utc(value)

    @model_validator(mode="after")
    def phase_matches_position(self) -> ExtractionCheckpointV1:
        if self.phase == "MATERIALIZING":
            valid = (
                isinstance(self.next_position, MaterializingPositionV1)
                and self.raw_file_identity_digest is None
                and self.parser_policy_digest is None
                and self.unit_batch_id is None
                and not self.is_terminal
            )
        elif self.phase == "PARSING":
            valid = (
                isinstance(self.next_position, (PdfPositionV1, DocxPositionV1, TxtPositionV1))
                and self.raw_file_identity_digest is not None
                and self.parser_policy_digest is not None
                and not self.is_terminal
            )
        else:
            valid = (
                isinstance(self.next_position, TerminalPositionV1)
                and self.raw_file_identity_digest is not None
                and self.parser_policy_digest is not None
                and self.unit_batch_id is not None
                and self.is_terminal
            )
        if not valid:
            raise ValueError("checkpoint phase/position binding mismatch")
        return self


__all__ = [
    "CheckpointPositionV1",
    "DocxPositionV1",
    "ExtractionCheckpointV1",
    "MaterializingPositionV1",
    "PdfPositionV1",
    "TerminalPositionV1",
    "TxtPositionV1",
]
