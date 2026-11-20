"""Collection, business-key and source-reference record reads."""

from .read_entities import _ReadQuery


class ReadRecords(_ReadQuery):
    query_kinds = frozenset({"LIST_RECORDS"})


__all__ = ["ReadRecords"]
