"""Module-local bounded worker entrypoints; global Celery activation remains closed."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from data_platform.layer2.cleaning_normalization.composition import (
    CleaningNormalizationComposition,
)
from data_platform.layer2.cleaning_normalization.public.v1 import (
    NormalizationInputBindingV1,
    OutputKind,
    PolicyBindingV1,
)
from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepCommandV1


@dataclass(frozen=True, slots=True)
class CleaningNormalizationTasks:
    """Transport-neutral entrypoints registered only by an explicitly enabled runtime."""

    composition: CleaningNormalizationComposition

    def claim(self, command: ProcessingStepCommandV1) -> object:
        return self.composition.consume_step(command)

    def resolve(
        self,
        input_binding: NormalizationInputBindingV1,
        policy_binding: PolicyBindingV1,
        output_kind: OutputKind,
    ) -> object:
        return self.composition.resolve_input(input_binding, policy_binding, output_kind)

    def normalize(self, **work: Any) -> object:
        return self.composition.normalize_next_unit(**work)

    def seal(self, **work: Any) -> object:
        return self.composition.seal_batch(**work)

    def recover(self, organization_id: str, session_id: UUID) -> object:
        return self.composition.recover_normalization(organization_id, session_id)


def execute_normalization(payload: bytes, handler: Callable[[bytes], object]) -> object:
    return handler(payload)


def recover_normalization(payload: bytes, handler: Callable[[bytes], object]) -> object:
    return handler(payload)


__all__ = [
    "CleaningNormalizationTasks",
    "execute_normalization",
    "recover_normalization",
]
