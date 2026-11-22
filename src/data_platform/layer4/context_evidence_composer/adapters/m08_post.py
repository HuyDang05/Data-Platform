"""Provisional typed handoff for an accepted M08 POST consumer."""

from ..public.v1.context import ComposedContextV1


def post_handoff(context: ComposedContextV1, *, accepted: bool = False) -> ComposedContextV1:
    if not accepted:
        raise RuntimeError("M08 POST handoff is not accepted")
    return context


__all__ = ["post_handoff"]
