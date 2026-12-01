"""Checkpoint-bound extraction recovery decisions."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from data_platform.layer2_processing.m03_document_extraction.domain import (
    ExtractionCheckpoint,
    ExtractionSession,
)


@dataclass(frozen=True, slots=True)
class RecoveryDecision:
    action: Literal["MATERIALIZE", "PARSE", "SEAL", "RETURN_TERMINAL"]
    checkpoint: ExtractionCheckpoint | None


def recover(
    session: ExtractionSession,
    checkpoint: ExtractionCheckpoint | None,
    *,
    now: datetime,
) -> RecoveryDecision:
    if now > session.deadline_at:
        raise ValueError("L2-M03-DEADLINE-EXCEEDED")
    if session.state == "SUCCEEDED":
        return RecoveryDecision("RETURN_TERMINAL", checkpoint)
    if checkpoint is None or checkpoint.phase == "MATERIALIZING":
        return RecoveryDecision("MATERIALIZE", checkpoint)
    if checkpoint.phase == "PARSING":
        return RecoveryDecision("PARSE", checkpoint)
    return RecoveryDecision("SEAL", checkpoint)


__all__ = ["RecoveryDecision", "recover"]
