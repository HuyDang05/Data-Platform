"""Canonical M03 event construction helpers."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID


def build_event(
    *,
    event_id: UUID,
    event_type: str,
    organization_id: str,
    aggregate_id: UUID,
    aggregate_version: int,
    correlation_id: UUID,
    occurred_at: datetime,
    payload: dict[str, Any],
    causation_id: UUID | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "event_id": str(event_id),
        "event_type": event_type,
        "event_version": "1.0",
        "occurred_at": occurred_at.isoformat(),
        "producer": "L1-M03",
        "organization_id": organization_id,
        "aggregate_id": str(aggregate_id),
        "aggregate_version": aggregate_version,
        "correlation_id": str(correlation_id),
        "causation_id": str(causation_id) if causation_id else None,
        "payload": payload,
    }


def publication_event_types(change_type: str) -> tuple[str, ...]:
    if change_type == "NO_CHANGE":
        return ()
    return (
        "layer1.source-manifest.published.v1",
        "layer1.source.status-changed.v1",
    )
