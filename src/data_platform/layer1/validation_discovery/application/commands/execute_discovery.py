"""Bounded, transactional discovery page acceptance."""

from __future__ import annotations

from datetime import datetime

from ...contracts.v1 import TechnicalDiscoveryPageV1
from ...domain.discovery import DiscoveryCheckpoint, PageIdentity
from ...domain.runs import RunAggregate
from ...domain.values import RunState


def accept_page(
    checkpoint: DiscoveryCheckpoint,
    page: TechnicalDiscoveryPageV1,
    *,
    run: RunAggregate,
) -> DiscoveryCheckpoint:
    identity = PageIdentity(
        page.page_id,
        page.page_sequence,
        page.page_fingerprint,
        len(page.items),
        page.page_byte_size,
    )
    cursor = page.next_cursor.opaque_value if page.next_cursor else None
    checksum = page.next_cursor.binding_checksum if page.next_cursor else None
    return checkpoint.accept(
        identity,
        budget=run.snapshot.budget,
        completed_scopes=set(page.coverage_delta.completed_scopes),
        unresolved_scopes=set(page.coverage_delta.unresolved_scopes),
        warnings=set(page.coverage_delta.warning_codes),
        cursor=cursor,
        cursor_checksum=checksum,
    )


def complete_discovery(run: RunAggregate, *, now: datetime, partial: bool) -> RunAggregate:
    return run.finish(RunState.PARTIAL if partial else RunState.SUCCEEDED, now=now)
