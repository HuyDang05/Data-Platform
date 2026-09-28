"""Logical Layer 2 outbox identity. F008 does not dispatch extractors."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

ENQUEUE_STRUCTURED_EXTRACTION = "enqueue_structured_extraction"


def logical_outbox_key(
    tenant_id: str, run_id: UUID, command_type: str
) -> tuple[str, UUID, str]:
    return (tenant_id, run_id, command_type)


def enqueue_structured_extraction_command(
    *,
    tenant_id: str,
    run_id: UUID,
    route: str,
    correlation_id: UUID,
    created_at: datetime,
    command_id: UUID | None = None,
) -> dict[str, object]:
    return {
        "command_id": command_id or uuid4(),
        "tenant_id": tenant_id,
        "run_id": run_id,
        "command_type": ENQUEUE_STRUCTURED_EXTRACTION,
        "payload": {
            "run_id": str(run_id),
            "tenant_id": tenant_id,
            "route": route,
            "correlation_id": str(correlation_id),
        },
        "state": "PENDING",
        "correlation_id": correlation_id,
        "created_at": created_at,
    }
