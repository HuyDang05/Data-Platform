"""Audited bounded cleanup and retained-fingerprint verification."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from ...domain.canonicalization import fingerprint
from ...domain.retention import RetainedRecord, cleanup_batch


def select_cleanup(records: list[RetainedRecord], *, now: datetime, limit: int) -> tuple[UUID, ...]:
    return cleanup_batch(records, now=now, limit=limit)


def verify_fingerprint(structure: object, expected: str) -> bool:
    return fingerprint(structure) == expected
