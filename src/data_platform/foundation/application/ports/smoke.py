"""Application-owned persistence and publishing ports for diagnostic smoke runs."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class NewSmokeRun:
    id: UUID
    environment_id: str
    tenant_id: str
    actor_id: str
    idempotency_key: str
    request_fingerprint: str
    request_payload: Mapping[str, object]
    correlation_id: UUID
    deadline_at: datetime
    retained_until: datetime
    build_version: str
    source_revision: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class SmokeRunRecord:
    id: UUID
    schema_version: str
    producer: str
    environment_id: str
    tenant_id: str
    actor_id: str
    idempotency_key: str
    request_fingerprint: str
    request_payload: Mapping[str, object]
    correlation_id: UUID
    state: str
    dispatch_state: str
    dispatch_attempt_count: int
    execution_attempt_count: int
    execution_token: UUID | None
    deadline_at: datetime
    result_payload: Mapping[str, object] | None
    error_code: str | None
    error_message: str | None
    retryable: bool | None
    build_version: str
    source_revision: str
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    retained_until: datetime
    row_version: int

    @property
    def terminal(self) -> bool:
        return self.state in {"succeeded", "failed", "timed_out"}


@dataclass(frozen=True, slots=True)
class InsertSmokeRunResult:
    record: SmokeRunRecord
    created: bool


@dataclass(frozen=True, slots=True)
class ClaimSmokeRunResult:
    outcome: Literal["claimed", "terminal", "conflict", "duplicate", "expired", "exhausted"]
    record: SmokeRunRecord


@dataclass(frozen=True, slots=True)
class PublishOutcome:
    confirmed: bool
    attempts: int


class SmokeRepository(Protocol):
    """Durable source of truth for a logical smoke run."""

    def insert_or_fetch(self, new_run: NewSmokeRun) -> InsertSmokeRunResult:
        """Atomically create or fetch one full-scope idempotency row."""
        ...

    def get_scoped(
        self, *, run_id: UUID, environment_id: str, tenant_id: str, actor_id: str
    ) -> SmokeRunRecord | None:
        """Read a run only through its complete authorization scope."""
        ...

    def record_dispatch(
        self, *, run_id: UUID, attempts: int, confirmed: bool, now: datetime
    ) -> SmokeRunRecord:
        """Increase the lifetime dispatch count and record publish confirmation."""
        ...

    def claim(
        self,
        *,
        run_id: UUID,
        execution_token: UUID,
        environment_id: str,
        tenant_id: str,
        payload_checksum: str,
        now: datetime,
        max_attempts: int,
        redelivery_after_seconds: float,
    ) -> ClaimSmokeRunResult | None:
        """Claim one delivery under row lock and the durable execution budget."""
        ...

    def complete_success(
        self,
        *,
        run_id: UUID,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
        retained_until: datetime,
    ) -> bool:
        """Write the only effective success using terminal compare-and-set."""
        ...

    def complete_failure(
        self,
        *,
        run_id: UUID,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
        retained_until: datetime,
    ) -> bool:
        """Write a safe terminal failure using compare-and-set."""
        ...

    def materialize_timeout_scoped(
        self,
        *,
        run_id: UUID,
        environment_id: str,
        tenant_id: str,
        actor_id: str,
        now: datetime,
        retained_until: datetime,
    ) -> SmokeRunRecord | None:
        """Materialize one expired active run and return its scoped state."""
        ...

    def reconcile_expired(self, *, now: datetime, retained_until: datetime, limit: int) -> int:
        """Materialize at most limit expired rows without replaying them."""
        ...


class SmokePublisher(Protocol):
    """Publish a reference-only message for an already durable run."""

    def publish(self, message: Mapping[str, object], *, task_id: UUID) -> PublishOutcome:
        """Publish within the configured finite operation and retry budget."""
        ...
