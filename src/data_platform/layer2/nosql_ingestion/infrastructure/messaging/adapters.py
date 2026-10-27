"""At-least-once command and status transport adapters."""

from collections.abc import Callable

from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepCommandV1

from .serialization import deserialize_command


class StepCommandConsumer:
    def __init__(self, consume: Callable[[ProcessingStepCommandV1], object]) -> None:
        self._consume = consume

    def __call__(self, payload: bytes) -> object:
        return self._consume(deserialize_command(payload))


class InMemoryStatusPublisher:
    def __init__(self) -> None:
        self.messages: list[bytes] = []

    def publish(self, payload: bytes) -> None:
        self.messages.append(payload)


__all__ = ["InMemoryStatusPublisher", "StepCommandConsumer"]
