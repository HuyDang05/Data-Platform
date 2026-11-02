"""Immutable checkpoint chains for materialization and parser units."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from .errors import CheckpointMismatch

Phase = Literal["MATERIALIZING", "PARSING", "TERMINAL"]
PositionKind = Literal["RAW_BYTES", "PDF", "DOCX", "TXT", "EOF"]


@dataclass(frozen=True, slots=True)
class CheckpointPosition:
    kind: PositionKind
    primary: int
    secondary: int | None = None

    def __post_init__(self) -> None:
        minimum = 0 if self.kind in {"RAW_BYTES", "TXT", "EOF"} else 1
        if self.primary < minimum:
            raise ValueError("checkpoint position cannot move before format origin")
        if self.secondary is not None and self.secondary < 1:
            raise ValueError("secondary position is one-based")

    @property
    def order_key(self) -> tuple[int, int]:
        # No secondary means the primary unit is complete, so it sorts after every
        # continuation inside that same page/body block.
        return (self.primary, self.secondary if self.secondary is not None else 2**63 - 1)


@dataclass(frozen=True, slots=True)
class ExtractionCheckpoint:
    reference_id: UUID
    sequence: int
    source_binding_digest: str
    phase: Phase
    position: CheckpointPosition
    prior_reference_id: UUID | None = None
    raw_file_identity_digest: str | None = None
    parser_policy_digest: str | None = None
    unit_batch_id: str | None = None

    def __post_init__(self) -> None:
        if self.sequence < 1:
            raise ValueError("checkpoint sequence must be positive")
        expected_kinds = {
            "MATERIALIZING": {"RAW_BYTES"},
            "PARSING": {"PDF", "DOCX", "TXT"},
            "TERMINAL": {"EOF"},
        }
        if self.position.kind not in expected_kinds[self.phase]:
            raise ValueError("checkpoint phase and position mismatch")
        if self.phase != "MATERIALIZING" and (
            self.raw_file_identity_digest is None or self.parser_policy_digest is None
        ):
            raise ValueError("parser checkpoint requires immutable file and policy")
        if (self.phase == "TERMINAL") != (self.unit_batch_id is not None):
            raise ValueError("only a terminal checkpoint binds the sealed unit batch")

    def assert_successor(self, candidate: ExtractionCheckpoint) -> None:
        if candidate.source_binding_digest != self.source_binding_digest:
            raise CheckpointMismatch()
        if candidate.sequence != self.sequence + 1:
            raise CheckpointMismatch()
        if candidate.prior_reference_id != self.reference_id:
            raise CheckpointMismatch()
        phases = {"MATERIALIZING": 0, "PARSING": 1, "TERMINAL": 2}
        if phases[candidate.phase] < phases[self.phase]:
            raise CheckpointMismatch()
        if (
            candidate.phase == self.phase
            and candidate.position.order_key <= self.position.order_key
        ):
            raise CheckpointMismatch()
        if self.raw_file_identity_digest is not None and (
            candidate.raw_file_identity_digest != self.raw_file_identity_digest
            or candidate.parser_policy_digest != self.parser_policy_digest
        ):
            raise CheckpointMismatch()


__all__ = ["CheckpointPosition", "ExtractionCheckpoint", "Phase", "PositionKind"]
