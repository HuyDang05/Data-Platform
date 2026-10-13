"""Discovery replay, checkpoint, coverage, and budget rules."""

from __future__ import annotations

from dataclasses import dataclass, replace

from .errors import BudgetExceeded, CorruptReplay, SnapshotMismatch
from .values import ExecutionBudget, RunSnapshot


@dataclass(frozen=True, slots=True)
class PageIdentity:
    page_id: str
    sequence: int
    fingerprint: str
    item_count: int
    byte_size: int

    def __post_init__(self) -> None:
        if not 1 <= self.item_count <= 1000:
            raise BudgetExceeded("page must contain 1..1000 items")
        if not 1 <= self.byte_size <= 1_048_576:
            raise BudgetExceeded("page exceeds the 1 MiB contract bound")


@dataclass(frozen=True, slots=True)
class DiscoveryCheckpoint:
    accepted_pages: tuple[PageIdentity, ...] = ()
    accepted_items: int = 0
    accepted_bytes: int = 0
    completed_scopes: frozenset[str] = frozenset()
    unresolved_scopes: frozenset[str] = frozenset()
    warning_codes: frozenset[str] = frozenset()
    cursor: str | None = None
    cursor_checksum: str | None = None

    def accept(
        self,
        page: PageIdentity,
        *,
        budget: ExecutionBudget,
        completed_scopes: set[str] | None = None,
        unresolved_scopes: set[str] | None = None,
        warnings: set[str] | None = None,
        cursor: str | None = None,
        cursor_checksum: str | None = None,
    ) -> DiscoveryCheckpoint:
        previous = next(
            (item for item in self.accepted_pages if item.page_id == page.page_id), None
        )
        if previous is not None:
            if previous.fingerprint != page.fingerprint:
                raise CorruptReplay("same page identity has a different fingerprint")
            return self
        pages = (*self.accepted_pages, page)
        items = self.accepted_items + page.item_count
        byte_count = self.accepted_bytes + page.byte_size
        if (
            len(pages) > budget.max_pages
            or items > budget.max_items
            or byte_count > budget.max_bytes
        ):
            raise BudgetExceeded("discovery budget exhausted")
        return replace(
            self,
            accepted_pages=pages,
            accepted_items=items,
            accepted_bytes=byte_count,
            completed_scopes=self.completed_scopes | frozenset(completed_scopes or ()),
            unresolved_scopes=self.unresolved_scopes | frozenset(unresolved_scopes or ()),
            warning_codes=self.warning_codes | frozenset(warnings or ()),
            cursor=cursor,
            cursor_checksum=cursor_checksum,
        )


def require_resume_snapshot(original: RunSnapshot, current: RunSnapshot) -> None:
    try:
        original.require_same(current)
    except SnapshotMismatch as error:
        raise SnapshotMismatch(
            "partial discovery cannot resume against a changed snapshot"
        ) from error
