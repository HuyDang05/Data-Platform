"""Lease/checkpoint recovery scan adapter."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any


def recoverable_sessions(
    rows: Iterable[Any], *, now: datetime, limit: int = 100
) -> tuple[Any, ...]:
    if not 1 <= limit <= 1000:
        raise ValueError("recovery scan limit out of bounds")
    eligible = [row for row in rows if row.state == "RUNNING" and row.lease_expires_at <= now]
    return tuple(sorted(eligible, key=lambda row: (row.lease_expires_at, row.identity))[:limit])


__all__ = ["recoverable_sessions"]
