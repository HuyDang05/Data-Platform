"""Deprecated compatibility shim for the pre-M06 read-only boundary.

New callers use :mod:`data_platform.layer4.metadata_lineage_retriever`. This shim deliberately
retains the old DRAFT L3 DTO behavior until callers migrate; it never enables new M06 capabilities.
"""

from typing import Protocol

from data_platform.layer3.metadata_lineage.public.v1 import (
    HeadReadRequestV1,
    HeadReadResultV1,
    LineageReadRequestV1,
    LineageReadResultV1,
)


class HeadReaderV1(Protocol):
    def execute(self, request: HeadReadRequestV1) -> HeadReadResultV1: ...


class LineageReaderV1(Protocol):
    def execute(self, request: LineageReadRequestV1) -> LineageReadResultV1: ...


class MetadataLineageReader:
    """Expose public-contract reads only; Layer 4 cannot mutate the M04 catalog."""

    def __init__(self, head_reader: HeadReaderV1, lineage_reader: LineageReaderV1) -> None:
        self._head_reader = head_reader
        self._lineage_reader = lineage_reader

    def completed_head(self, request: HeadReadRequestV1) -> HeadReadResultV1:
        result = self._head_reader.execute(request)
        if result.status == "CURRENT" and (
            result.manifest_id is None or result.receipt_id is None or result.head_token is None
        ):
            raise RuntimeError("L3_M04_INCOMPLETE_HEAD")
        return result

    def lineage(self, request: LineageReadRequestV1) -> LineageReadResultV1:
        return self._lineage_reader.execute(request)


__all__ = ["HeadReaderV1", "LineageReaderV1", "MetadataLineageReader"]
