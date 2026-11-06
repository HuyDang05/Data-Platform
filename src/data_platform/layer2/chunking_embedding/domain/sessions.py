"""Session, checkpoint, fence and chunk-set state machines."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum


class SessionState(StrEnum):
    NEW = "NEW"
    RUNNING = "RUNNING"
    CANCELLING = "CANCELLING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class SetState(StrEnum):
    DRAFT = "DRAFT"
    READY = "READY"
    COMMITTED = "COMMITTED"
    SUPERSEDED = "SUPERSEDED"


@dataclass(frozen=True, slots=True)
class Checkpoint:
    phase: str
    partition_ordinal: int
    batch_ordinal: int
    fence: int

    def advance(
        self, *, phase: str, partition_ordinal: int, batch_ordinal: int, fence: int
    ) -> Checkpoint:
        if fence != self.fence:
            raise ValueError("stale fence")
        if (partition_ordinal, batch_ordinal) < (self.partition_ordinal, self.batch_ordinal):
            raise ValueError("checkpoint cannot move backwards")
        return Checkpoint(phase, partition_ordinal, batch_ordinal, fence)


@dataclass(frozen=True, slots=True)
class ChunkSession:
    session_id: str
    input_root: str
    policy_root: str
    profile_root: str
    fence: int
    state: SessionState = SessionState.NEW

    def start(self, fence: int) -> ChunkSession:
        if self.state != SessionState.NEW or fence != self.fence:
            raise ValueError("session cannot start")
        return replace(self, state=SessionState.RUNNING)

    def cancel(self, fence: int) -> ChunkSession:
        if fence != self.fence or self.state not in {SessionState.RUNNING, SessionState.CANCELLING}:
            raise ValueError("session cannot cancel")
        return replace(self, state=SessionState.CANCELLED)


@dataclass(frozen=True, slots=True)
class ChunkSet:
    chunk_set_id: str
    generation: int
    state: SetState = SetState.DRAFT
    successor_id: str | None = None

    def ready(self, *, all_chunks_terminal: bool, citations_valid: bool) -> ChunkSet:
        if self.state != SetState.DRAFT or not (all_chunks_terminal and citations_valid):
            raise ValueError("chunk set is not ready")
        return replace(self, state=SetState.READY)

    def commit(
        self,
        *,
        required_embeddings_complete: bool,
        staging_receipts_valid: bool,
        real_execution: bool = True,
    ) -> ChunkSet:
        if self.state != SetState.READY or not all(
            (required_embeddings_complete, staging_receipts_valid, real_execution)
        ):
            raise ValueError("chunk set cannot commit")
        return replace(self, state=SetState.COMMITTED)

    def supersede(self, successor_id: str) -> ChunkSet:
        if self.state not in {SetState.READY, SetState.COMMITTED} or not successor_id:
            raise ValueError("chunk set cannot be superseded")
        return replace(self, state=SetState.SUPERSEDED, successor_id=successor_id)


__all__ = ["Checkpoint", "ChunkSession", "ChunkSet", "SessionState", "SetState"]
