"""M05 adapter fails closed until roles are accepted in the canonical handoff."""

from ..public.v1 import AuthorizedQueryContextV1


def to_m05(context: AuthorizedQueryContextV1) -> None:
    del context
    raise ValueError("L4-FILTER-UNSUPPORTED: M05 consumer requires unbound roles")
