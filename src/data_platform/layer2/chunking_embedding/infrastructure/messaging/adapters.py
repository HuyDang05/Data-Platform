"""Safe M01/M08/Layer5 transport adapters."""

from __future__ import annotations

from .serialization import safe_message


class M07TransportAdapter:
    def __init__(self, send: object) -> None:
        if not callable(send):
            raise TypeError("transport send must be callable")
        self._send = send

    def publish(self, topic: str, message: dict[str, object]) -> None:
        self._send(topic, safe_message(message))


__all__ = ["M07TransportAdapter"]
