"""Ports for materializing one M04 route into curated pages."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Protocol

from data_platform.layer3_storage.m01_curated_store.public.v1.write import (
    CuratedItemV1,
    MemberOutputRefV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteCheckpointV1,
)


class CuratedSourceError(ValueError):
    """A permanent source problem (missing, mismatched or unmappable owner data)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class CuratedSourceUnavailable(RuntimeError):
    """A transient source problem; the route is retried."""

    def __init__(self, code: str = "L3-M01-SOURCE-UNAVAILABLE") -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class CuratedPageDraft:
    page_key: str
    page_number: int
    page_checksum: str
    items: tuple[CuratedItemV1, ...]
    skipped_items: int = 0
    notes: tuple[str, ...] = field(default=())
    #: Entity pages only: the M04 output behind each member item of this page.
    member_output_refs: tuple[MemberOutputRefV1, ...] = field(default=())


class CuratedPageSource(Protocol):
    def pages(self, route: MaterializationRouteV1) -> Iterator[CuratedPageDraft]: ...


class RouteAuthority(Protocol):
    """The M04 surface a store needs while it materializes one route."""

    def checkpoint(self, route: MaterializationRouteV1) -> RouteCheckpointV1: ...

    def register_references(
        self, route: MaterializationRouteV1, references: dict[str, tuple[str, ...]]
    ) -> None: ...

    def acknowledge(
        self, route: MaterializationRouteV1, *, page_number: int, item_root: str, item_count: int
    ) -> None: ...


__all__ = [
    "CuratedPageDraft",
    "CuratedPageSource",
    "CuratedSourceError",
    "CuratedSourceUnavailable",
    "RouteAuthority",
]
