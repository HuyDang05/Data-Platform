"""In-memory intake persistence for Layer 2 tests."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from data_platform.layer2.domain.run_states import InboxStatus


class MemoryIntakeUnit:
    def __init__(self, store: MemoryIntakeStore) -> None:
        self._store = store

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
    ) -> UUID:
        existing = self.get_inbox(tenant_id, event_id)
        if existing is not None:
            return UUID(str(existing["inbox_id"]))
        inbox_id = uuid4()
        now = datetime.now(tz=UTC)
        self._store.inbox[(tenant_id, event_id)] = {
            "inbox_id": inbox_id,
            "tenant_id": tenant_id,
            "event_id": event_id,
            "event_type": event_type,
            "schema_version": schema_version,
            "payload_sha256": payload_sha256,
            "correlation_id": correlation_id,
            "processing_plan_id": processing_plan_id,
            "processing_plan_version": processing_plan_version,
            "status": status.value,
            "run_id": None,
            "error_code": None,
            "received_at": now,
            "updated_at": now,
        }
        return inbox_id

    def get_run(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None:
        row = self._store.runs.get(run_id)
        if row is None or row["tenant_id"] != tenant_id:
            return None
        return dict(row)

    def get_run_by_plan(
        self, tenant_id: str, plan_id: UUID, version: int
    ) -> dict[str, object] | None:
        for row in self._store.runs.values():
            if (
                row["tenant_id"] == tenant_id
                and row["processing_plan_id"] == plan_id
                and row["processing_plan_version"] == version
            ):
                return dict(row)
        return None

    def get_inbox(self, tenant_id: str, event_id: UUID) -> dict[str, object] | None:
        row = self._store.inbox.get((tenant_id, event_id))
        return dict(row) if row is not None else None

    def persist_queued_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
        snapshot: Mapping[str, Any],
        step: Mapping[str, Any] | None,
        outbox: Mapping[str, Any],
    ) -> None:
        run_id = run["run_id"]
        tenant_id = str(run["tenant_id"])
        self._store.runs[run_id] = dict(run)
        self._store.snapshots[run_id] = dict(snapshot)
        if step is not None:
            self._store.steps.append(dict(step))
        self._store.outbox.append(dict(outbox))
        inbox = self._store.inbox[(tenant_id, inbox_event_id)]
        inbox["status"] = InboxStatus.ACCEPTED.value
        inbox["run_id"] = run_id
        inbox["updated_at"] = datetime.now(tz=UTC)


class MemoryIntakeStore:
    def __init__(self) -> None:
        self.inbox: dict[tuple[str, UUID], dict[str, object]] = {}
        self.runs: dict[UUID, dict[str, object]] = {}
        self.snapshots: dict[UUID, dict[str, object]] = {}
        self.steps: list[dict[str, object]] = []
        self.outbox: list[dict[str, object]] = []
        self.source_adapter_calls = 0

    @contextmanager
    def transaction(self) -> Iterator[MemoryIntakeUnit]:
        yield MemoryIntakeUnit(self)


class FakePlanReader:
    def __init__(self, document: object) -> None:
        self._document = document
        self.calls = 0

    def read(self, tenant_id: str, plan_id: UUID, *, version: int) -> object | None:
        del tenant_id, plan_id, version
        self.calls += 1
        return self._document
