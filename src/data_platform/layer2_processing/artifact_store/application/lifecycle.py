"""Artifact lifecycle and final-publication gates independent of storage providers."""

from data_platform.layer2_processing.contracts.v2 import (
    ArtifactLifecycleState,
    Layer2PublicationState,
)

_TRANSITIONS = {
    ArtifactLifecycleState.STAGING: {ArtifactLifecycleState.STAGED, ArtifactLifecycleState.FAILED},
    ArtifactLifecycleState.STAGED: {ArtifactLifecycleState.VERIFIED, ArtifactLifecycleState.FAILED},
    ArtifactLifecycleState.VERIFIED: {
        ArtifactLifecycleState.COMMITTED,
        ArtifactLifecycleState.QUARANTINED,
    },
    ArtifactLifecycleState.COMMITTED: {
        ArtifactLifecycleState.WAITING_PUBLICATION,
        ArtifactLifecycleState.EXPIRED,
    },
    ArtifactLifecycleState.WAITING_PUBLICATION: {
        ArtifactLifecycleState.VISIBLE,
        ArtifactLifecycleState.QUARANTINED,
        ArtifactLifecycleState.EXPIRED,
    },
    ArtifactLifecycleState.VISIBLE: {ArtifactLifecycleState.EXPIRED},
    ArtifactLifecycleState.QUARANTINED: {
        ArtifactLifecycleState.VERIFIED,
        ArtifactLifecycleState.EXPIRED,
    },
    ArtifactLifecycleState.FAILED: {ArtifactLifecycleState.STAGING, ArtifactLifecycleState.EXPIRED},
    ArtifactLifecycleState.EXPIRED: {ArtifactLifecycleState.DELETED},
    ArtifactLifecycleState.DELETED: set(),
}


def require_transition(current: ArtifactLifecycleState, target: ArtifactLifecycleState) -> None:
    if target not in _TRANSITIONS[current]:
        raise ValueError(f"L2-ARTIFACT-STATE-TRANSITION-DENIED:{current}:{target}")


def publication_gate(completed_modules: frozenset[str]) -> Layer2PublicationState:
    required = frozenset(
        {"L2-M01", "L2-M02", "L2-M03", "L2-M04", "L2-M05", "L2-M06", "L2-M07", "L2-M08"}
    )
    if not required.issubset(completed_modules):
        return Layer2PublicationState.BLOCKED_INCOMPLETE_LAYER2
    return Layer2PublicationState.READY_FOR_FINAL_PUBLICATION


def readable(state: ArtifactLifecycleState) -> bool:
    return state in {
        ArtifactLifecycleState.COMMITTED,
        ArtifactLifecycleState.WAITING_PUBLICATION,
        ArtifactLifecycleState.VISIBLE,
    }


__all__ = ["publication_gate", "readable", "require_transition"]
