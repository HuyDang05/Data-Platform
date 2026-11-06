"""Idempotent workflow-step intake."""

from __future__ import annotations

from dataclasses import dataclass

from ...domain.sessions import ChunkSession


@dataclass(frozen=True, slots=True)
class ConsumedStep:
    effect_id: str
    session: ChunkSession
    duplicate: bool


def consume_step(
    *,
    effect_id: str,
    session_id: str,
    input_root: str,
    policy_root: str,
    profile_root: str,
    fence: int,
    claimed_effect_ids: frozenset[str],
) -> ConsumedStep:
    session = ChunkSession(session_id, input_root, policy_root, profile_root, fence)
    if effect_id in claimed_effect_ids:
        return ConsumedStep(effect_id, session, True)
    return ConsumedStep(effect_id, session.start(fence), False)


__all__ = ["ConsumedStep", "consume_step"]
