"""Transport-neutral durable run orchestration."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from ..domain.runs import RunAggregate
from ..domain.values import RunSnapshot, RunState


class DurableRunStore(Protocol):
    def create(self, kind: str, run: RunAggregate, idempotency_key: str) -> UUID: ...
    def get(self, kind: str, run_id: UUID) -> RunAggregate | None: ...
    def save(self, kind: str, run: RunAggregate) -> None: ...


class RunDispatcher(Protocol):
    def dispatch(self, kind: str, run_id: UUID) -> None: ...


class DurableRunCoordinator:
    def __init__(self, store: DurableRunStore, dispatcher: RunDispatcher) -> None:
        self._store, self._dispatcher = store, dispatcher

    def request(self, kind: str, snapshot: RunSnapshot, run_id: UUID, idempotency_key: str) -> UUID:
        persisted = self._store.create(kind, RunAggregate(run_id, snapshot), idempotency_key)
        self._dispatcher.dispatch(kind, persisted)
        return persisted

    def cancel(self, kind: str, run_id: UUID, now: datetime) -> RunAggregate:
        run = self._required(kind, run_id)
        cancelled = run.finish(RunState.CANCELLED, now=now, code="CANCELLED_BY_CALLER")
        self._store.save(kind, cancelled)
        return cancelled

    def get(self, kind: str, run_id: UUID) -> RunAggregate | None:
        """Return one persisted run without exposing the store implementation."""
        return self._store.get(kind, run_id)

    def resume(self, run_id: UUID, snapshot: RunSnapshot) -> RunAggregate:
        run = self._required("discovery", run_id).resume_partial(snapshot=snapshot)
        self._store.save("discovery", run)
        self._dispatcher.dispatch("discovery", run_id)
        return run

    def execute(
        self,
        kind: str,
        run_id: UUID,
        *,
        worker_id: str,
        now: datetime,
        handler: Callable[[RunAggregate], RunAggregate],
    ) -> RunAggregate:
        current = self._required(kind, run_id)
        if current.terminal:
            return current
        if now >= current.snapshot.deadline:
            expired = current.finish(RunState.EXPIRED, now=now, code="DEADLINE_EXPIRED")
            self._store.save(kind, expired)
            return expired
        claimed = current.claim(
            owner=worker_id,
            now=now,
            expires_at=min(now + timedelta(seconds=30), current.snapshot.deadline),
        )
        self._store.save(kind, claimed)
        outcome = handler(claimed)
        self._store.save(kind, outcome)
        return outcome

    def _required(self, kind: str, run_id: UUID) -> RunAggregate:
        run = self._store.get(kind, run_id)
        if run is None:
            raise LookupError(f"{kind} run was not found")
        return run
