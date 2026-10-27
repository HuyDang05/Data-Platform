"""Bounded reference-only outbox dispatcher."""

from collections.abc import Callable, Iterable


class StatusOutboxDispatcher:
    def __init__(self, publish: Callable[[bytes], None], *, hard_claim_limit: int = 200) -> None:
        self._publish = publish
        self._hard_claim_limit = hard_claim_limit

    def dispatch(self, payloads: Iterable[bytes], *, limit: int = 100) -> int:
        if not 1 <= limit <= self._hard_claim_limit:
            raise ValueError("outbox claim limit is invalid")
        published = 0
        for payload in payloads:
            if published >= limit:
                break
            self._publish(payload)
            published += 1
        return published


__all__ = ["StatusOutboxDispatcher"]
