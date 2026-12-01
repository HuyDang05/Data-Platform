"""Internal application commands/results with no adapter types."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PlanChunkSetCommand:
    organization_id: str
    command_id: str
    generation: int
    fence: int
    input_role: str
    input_root: str
    chunk_policy_root: str
    embedding_profile_root: str
    access_policy_root: str


@dataclass(frozen=True, slots=True)
class CommandResult:
    aggregate_id: str
    state: str
    checkpoint_ref: str | None = None
    blocker: str | None = None


@dataclass(frozen=True, slots=True)
class AuthorizationContext:
    organization_id: str
    subject_id: str
    access_partition: str
    sensitivity: str


__all__ = ["AuthorizationContext", "CommandResult", "PlanChunkSetCommand"]
