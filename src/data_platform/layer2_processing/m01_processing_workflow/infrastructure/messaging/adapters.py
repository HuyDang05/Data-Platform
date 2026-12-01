"""At-least-once transport adapters around application callables."""

from collections.abc import Callable

from data_platform.layer1_integration.contracts.v1 import EventEnvelopeV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepStatusV1,
    WorkflowControlCommandV1,
)

from .serialization import deserialize_message


class ManifestConsumer:
    def __init__(self, consume: Callable[[EventEnvelopeV1], object]) -> None:
        self._consume = consume

    def __call__(self, payload: bytes) -> object:
        return self._consume(EventEnvelopeV1.model_validate_json(payload))


class StatusConsumer:
    def __init__(self, apply: Callable[[ProcessingStepStatusV1], object]) -> None:
        self._apply = apply

    def __call__(self, payload: bytes) -> object:
        message = deserialize_message(payload)
        if not isinstance(message, ProcessingStepStatusV1):
            raise TypeError("expected processing step status")
        return self._apply(message)


class ControlConsumer:
    def __init__(self, control: Callable[[WorkflowControlCommandV1], object]) -> None:
        self._control = control

    def __call__(self, payload: bytes) -> object:
        message = deserialize_message(payload)
        if not isinstance(message, WorkflowControlCommandV1):
            raise TypeError("expected workflow control command")
        return self._control(message)


__all__ = ["ControlConsumer", "ManifestConsumer", "StatusConsumer"]
