"""Canonical 24-hour idempotency receipts."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from ..domain.canonicalization import fingerprint
from .models import CommandResult


class IdempotencyConflict(ValueError):
    """A key was reused for a different canonical request."""


@dataclass(frozen=True, slots=True)
class CommandReceipt:
    organization_id: str
    command_kind: str
    key: str
    request_hash: str
    result: CommandResult
    created_at: datetime
    expires_at: datetime


def request_hash(payload: dict[str, Any]) -> str:
    return fingerprint(payload)


def replay(
    receipt: CommandReceipt | None, *, expected_hash: str, now: datetime
) -> CommandResult | None:
    if receipt is None or now >= receipt.expires_at:
        return None
    if receipt.request_hash != expected_hash:
        raise IdempotencyConflict("idempotency key reused with a different request")
    return replace(receipt.result, replayed=True)


def make_receipt(
    *,
    organization_id: str,
    command_kind: str,
    key: str,
    request_hash_value: str,
    result: CommandResult,
    now: datetime,
) -> CommandReceipt:
    return CommandReceipt(
        organization_id,
        command_kind,
        key,
        request_hash_value,
        result,
        now,
        now + timedelta(hours=24),
    )
