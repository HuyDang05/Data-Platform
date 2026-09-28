"""Persistence port for Layer 2 intake."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractContextManager
from typing import Any, Protocol
from uuid import UUID

from data_platform.layer2.domain.run_states import InboxStatus


class IntakeUnitOfWork(Protocol):
    def upsert_inbox(
        self,
        *,
        tenant_id: str,
        event_id: UUID,
        event_type: str,
        schema_version: str,
        payload_sha256: str,
        correlation_id: UUID,
        processing_plan_id: UUID | None,
        processing_plan_version: int | None,
        status: InboxStatus,
    ) -> UUID: ...

    def get_run(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None: ...

    def get_run_by_plan(
        self, tenant_id: str, plan_id: UUID, version: int
    ) -> dict[str, object] | None: ...

    def get_inbox(self, tenant_id: str, event_id: UUID) -> dict[str, object] | None: ...

    def persist_queued_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
        snapshot: Mapping[str, Any],
        step: Mapping[str, Any] | None,
        outbox: Mapping[str, Any],
    ) -> bool: ...

    def persist_blocked_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
    ) -> bool: ...

    def attach_inbox(
        self,
        *,
        tenant_id: str,
        event_id: UUID,
        run_id: UUID | None,
        status: InboxStatus,
        error_code: str | None = None,
    ) -> None: ...

    def record_plan_read_attempt(self, tenant_id: str, event_id: UUID) -> int: ...


class IntakeStore(Protocol):
    def transaction(self) -> AbstractContextManager[IntakeUnitOfWork]: ...
