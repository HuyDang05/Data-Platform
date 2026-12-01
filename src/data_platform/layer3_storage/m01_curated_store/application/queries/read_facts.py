"""Accepted semantic fact reads by fact key or subject."""

from .read_entities import _ReadQuery


class ReadFacts(_ReadQuery):
    query_kinds = frozenset({"LIST_FACTS"})


__all__ = ["ReadFacts"]
