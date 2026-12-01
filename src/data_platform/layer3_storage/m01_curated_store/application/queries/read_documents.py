"""Ordered document element reads with source/citation bindings."""

from .read_entities import _ReadQuery


class ReadDocuments(_ReadQuery):
    query_kinds = frozenset({"LIST_DOCUMENT_ELEMENTS"})


__all__ = ["ReadDocuments"]
