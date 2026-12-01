"""Command receipt comparison and replay semantics."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

from data_platform.layer1_integration.m01_source_registry.application.models import (
    CommandMetadata,
    CommandReceipt,
    CommandResult,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.persistence import (
    CommandReceiptStore,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError

RECEIPT_RETENTION = timedelta(hours=24)


def find_replay(
    store: CommandReceiptStore,
    *,
    metadata: CommandMetadata,
    command_kind: str,
    request_hash: str,
) -> CommandResult | None:
    existing = store.get(metadata.context.organization_id, command_kind, metadata.idempotency_key)
    if existing is None or existing.expires_at <= metadata.occurred_at:
        return None
    if existing.request_hash != request_hash:
        raise SourceRegistryError(
            "L1-IDEMPOTENCY-CONFLICT",
            "idempotency key was used for a different command",
        )
    return replace(existing.result, replayed=True)


def make_receipt(
    *,
    metadata: CommandMetadata,
    command_kind: str,
    request_hash: str,
    result: CommandResult,
) -> CommandReceipt:
    return CommandReceipt(
        organization_id=metadata.context.organization_id,
        command_kind=command_kind,
        idempotency_key=metadata.idempotency_key,
        request_hash=request_hash,
        result=result,
        created_at=metadata.occurred_at,
        expires_at=metadata.occurred_at + RECEIPT_RETENTION,
    )
