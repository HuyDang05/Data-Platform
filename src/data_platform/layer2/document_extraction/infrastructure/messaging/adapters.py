"""At-least-once M01 command and reference-only status adapters."""

from collections.abc import Callable

from data_platform.layer2.document_extraction.application.commands import ConsumeStep
from data_platform.layer2.document_extraction.ports import StatusIntent

from .serialization import deserialize_command


class M01CommandAdapter:
    def __init__(self, consume: ConsumeStep) -> None:
        self._consume = consume

    def handle(self, payload: bytes) -> None:
        self._consume(deserialize_command(payload))


class ReferenceStatusPublisher:
    def __init__(self, publish: Callable[[bytes], None]) -> None:
        self._publish = publish

    def publish(self, intent: StatusIntent) -> None:
        self._publish(intent.payload)


__all__ = ["M01CommandAdapter", "ReferenceStatusPublisher"]
