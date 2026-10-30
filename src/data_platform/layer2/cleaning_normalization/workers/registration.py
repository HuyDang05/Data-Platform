"""Side-effect-free capability decision for module-local worker registration."""

from dataclasses import dataclass

NORMALIZATION_QUEUE = "layer2.m04.normalization.v1"
RECOVERY_QUEUE = "layer2.m04.recovery.v1"
REGISTERED_BY_DEFAULT = False


@dataclass(frozen=True, slots=True)
class CleaningNormalizationRegistration:
    enabled: bool
    normalization_queue: str = NORMALIZATION_QUEUE
    recovery_queue: str = RECOVERY_QUEUE


def cleaning_normalization_registration(
    *,
    contract_checkpoint_passed: bool,
    runtime_enabled: bool,
    checkpoint_approved: bool,
) -> CleaningNormalizationRegistration:
    return CleaningNormalizationRegistration(
        contract_checkpoint_passed and runtime_enabled and checkpoint_approved
    )


__all__ = [
    "NORMALIZATION_QUEUE",
    "RECOVERY_QUEUE",
    "REGISTERED_BY_DEFAULT",
    "CleaningNormalizationRegistration",
    "cleaning_normalization_registration",
]
