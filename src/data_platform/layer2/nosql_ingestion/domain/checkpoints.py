"""Immutable checkpoint chains and fail-closed resume validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .errors import CursorError


@dataclass(frozen=True, slots=True)
class Checkpoint:
    organization_id: str
    checkpoint_reference_id: UUID
    session_id: UUID
    sequence: int
    prior_checkpoint_reference_id: UUID | None
    cursor: str | None
    cursor_digest: str
    binding_digest: str
    batch_reference_id: UUID
    is_terminal: bool
    checksum: str
    committed_at: datetime

    def __post_init__(self) -> None:
        if self.sequence < 1 or self.is_terminal == (self.cursor is not None):
            raise CursorError()

    def require_follows(self, prior: Checkpoint) -> None:
        if not (
            self.organization_id == prior.organization_id
            and self.session_id == prior.session_id
            and self.binding_digest == prior.binding_digest
            and self.sequence == prior.sequence + 1
            and self.prior_checkpoint_reference_id == prior.checkpoint_reference_id
        ):
            raise CursorError()


def require_resume_binding(checkpoint: Checkpoint, *, organization_id: str, binding: str) -> None:
    if checkpoint.organization_id != organization_id or checkpoint.binding_digest != binding:
        raise CursorError()


__all__ = ["Checkpoint", "require_resume_binding"]
