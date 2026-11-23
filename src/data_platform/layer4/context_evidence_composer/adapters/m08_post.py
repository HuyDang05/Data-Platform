"""Versioned typed handoff to the M08 POST consumer."""

from typing import Protocol

from ..public.v1.context import ComposedContextV1


class M08PostConsumer(Protocol):
    def enforce(self, context: ComposedContextV1) -> object: ...


def post_handoff(context: ComposedContextV1, *, consumer: M08PostConsumer | None = None) -> object:
    """Dispatch to a concrete versioned consumer; no acceptance boolean can bypass M08."""

    if consumer is None:
        raise RuntimeError("M08 POST consumer is required")
    return consumer.enforce(context)


__all__ = ["M08PostConsumer", "post_handoff"]
