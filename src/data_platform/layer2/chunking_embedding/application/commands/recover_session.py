"""Bounded checkpoint recovery and cancellation."""

from __future__ import annotations

from dataclasses import dataclass

from ...domain.sessions import Checkpoint, ChunkSession


@dataclass(frozen=True, slots=True)
class RecoveryPlan:
    session: ChunkSession
    checkpoint: Checkpoint
    reconcile_effect_ids: tuple[str, ...]
    dispatch_allowed: bool


def recover_session(
    session: ChunkSession,
    checkpoint: Checkpoint,
    *,
    fence: int,
    uncertain_effect_ids: tuple[str, ...] = (),
    cancel: bool = False,
) -> RecoveryPlan:
    if fence != session.fence or fence != checkpoint.fence:
        raise ValueError("stale recovery fence")
    if cancel:
        return RecoveryPlan(session.cancel(fence), checkpoint, uncertain_effect_ids, False)
    return RecoveryPlan(session, checkpoint, uncertain_effect_ids, not uncertain_effect_ids)


__all__ = ["RecoveryPlan", "recover_session"]
