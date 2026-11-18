"""Exact-binding preflight for PlanChunkSet."""

from __future__ import annotations

from ...domain.errors import M07DomainError, M07ErrorCode
from ...domain.policies import satisfies_real_gate
from ...ports.embedding import ProviderCapability
from ..models import CommandResult, PlanChunkSetCommand


def plan_chunk_set(
    command: PlanChunkSetCommand,
    *,
    expected_input_root: str,
    expected_fence: int,
    capability: ProviderCapability,
    require_real: bool = False,
) -> CommandResult:
    if command.input_role not in {"NORMALIZED_INPUT", "SEMANTIC_BATCH"}:
        raise M07DomainError(M07ErrorCode.STALE_INPUT)
    if command.input_root != expected_input_root or command.fence != expected_fence:
        raise M07DomainError(M07ErrorCode.STALE_INPUT)
    if not all(
        (command.chunk_policy_root, command.embedding_profile_root, command.access_policy_root)
    ):
        raise M07DomainError(M07ErrorCode.PROFILE_MISSING)
    if not capability.available or capability.profile_fingerprint is None:
        return CommandResult(
            command.command_id,
            "BLOCKED",
            blocker=capability.blocker or M07ErrorCode.CAPABILITY_UNAVAILABLE.value,
        )
    if require_real and not satisfies_real_gate(capability.execution_kind):
        return CommandResult(command.command_id, "BLOCKED", blocker="TEST_FAKE_NOT_REAL")
    return CommandResult(command.command_id, "PLANNED")


__all__ = ["plan_chunk_set"]
