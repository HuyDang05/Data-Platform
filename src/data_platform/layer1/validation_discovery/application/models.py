"""Framework-neutral M03 application messages and projections."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from ..domain.values import RunSnapshot


@dataclass(frozen=True, slots=True)
class AccessContext:
    organization_id: str
    principal_id: str
    roles: frozenset[str]
    audience: str
    request_id: UUID
    correlation_id: UUID


@dataclass(frozen=True, slots=True)
class CommandMetadata:
    context: AccessContext
    idempotency_key: str
    occurred_at: datetime

    def __post_init__(self) -> None:
        if not 1 <= len(self.idempotency_key) <= 128:
            raise ValueError("idempotency key must be 1..128 characters")


@dataclass(frozen=True, slots=True)
class RunRequest:
    run_id: UUID
    snapshot: RunSnapshot
    metadata: CommandMetadata


@dataclass(frozen=True, slots=True)
class CommandResult:
    status_code: int
    body: dict[str, Any]
    location: str | None = None
    replayed: bool = False


@dataclass(frozen=True, slots=True)
class SafeProjection:
    organization_id: str
    resource_id: UUID
    values: dict[str, Any]
