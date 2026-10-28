"""Narrow callable adapters for command consumption and status publication."""

from collections.abc import Callable

from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepStatusV1

from .serialization import decode_command, encode_status


class CommandAdapter:
    def __init__(self, consume: Callable[[object], object]) -> None:
        self._consume = consume

    def __call__(self, payload: bytes) -> object:
        return self._consume(decode_command(payload))


class StatusAdapter:
    def __init__(self, publish: Callable[[bytes], None]) -> None:
        self._publish = publish

    def __call__(self, status: ProcessingStepStatusV1) -> None:
        self._publish(encode_status(status))


__all__ = ["CommandAdapter", "StatusAdapter"]
