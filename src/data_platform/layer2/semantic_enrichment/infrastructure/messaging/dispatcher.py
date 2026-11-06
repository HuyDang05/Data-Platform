"""Bounded idempotent transactional-outbox dispatcher."""

from collections.abc import Callable
from typing import Protocol


class PendingOutbox(Protocol):
    def pending(self, limit: int) -> tuple[tuple[str, bytes], ...]: ...
    def acknowledge(self, message_id: str) -> None: ...


class OutboxDispatcher:
    def __init__(
        self, outbox: PendingOutbox, publish: Callable[[bytes], bool], *, max_attempts: int = 5
    ) -> None:
        if max_attempts < 1 or max_attempts > 10:
            raise ValueError("outbox retry bound is invalid")
        self._outbox, self._publish, self._max_attempts = outbox, publish, max_attempts

    def dispatch(self, limit: int = 100) -> int:
        sent = 0
        for message_id, payload in self._outbox.pending(min(limit, 500)):
            for _ in range(self._max_attempts):
                if self._publish(payload):
                    self._outbox.acknowledge(message_id)
                    sent += 1
                    break
        return sent
