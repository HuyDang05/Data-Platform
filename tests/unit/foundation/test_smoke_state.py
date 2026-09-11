"""Smoke state-machine and deadline policy tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.foundation.application.ports.smoke import (
    ClaimSmokeRunResult,
    NewSmokeRun,
    SmokeRunRecord,
)
from data_platform.foundation.application.use_cases.reconcile_smoke import ReconcileExpiredSmokeRuns
from data_platform.foundation.application.use_cases.smoke import (
    deadline_failure,
    deterministic_result,
    may_claim,
)
from data_platform.foundation.infrastructure.db.models import SmokeRun
from data_platform.foundation.infrastructure.db.smoke_repository import SqlSmokeRepository
from data_platform.foundation.workers.smoke_task import (
    SmokeTaskHandler,
    TransientSmokeFailure,
    WorkerRetryRequested,
)
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 10, 12, 0, tzinfo=UTC)


def _record(**overrides: object) -> SmokeRunRecord:
    values: dict[str, object] = {
        "id": UUID("11111111-1111-4111-8111-111111111111"),
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "environment_id": "f000-test",
        "tenant_id": "synthetic-tenant",
        "actor_id": "local-developer",
        "idempotency_key": "smoke-key-0001",
        "request_fingerprint": "a" * 64,
        "request_payload": {"probe": "ping", "nonce": "22222222-2222-4222-8222-222222222222"},
        "correlation_id": UUID("33333333-3333-4333-8333-333333333333"),
        "state": "queued",
        "dispatch_state": "pending",
        "dispatch_attempt_count": 0,
        "execution_attempt_count": 0,
        "execution_token": None,
        "deadline_at": NOW + timedelta(seconds=60),
        "result_payload": None,
        "error_code": None,
        "error_message": None,
        "retryable": None,
        "build_version": "0.1.0",
        "source_revision": "b" * 40,
        "created_at": NOW,
        "updated_at": NOW,
        "started_at": None,
        "completed_at": None,
        "retained_until": NOW + timedelta(hours=24),
        "row_version": 1,
    }
    values.update(overrides)
    return SmokeRunRecord(**values)  # type: ignore[arg-type]


@pytest.mark.unit
def test_claim_policy_enforces_active_state_deadline_and_attempt_budget() -> None:
    queued = _record()
    running = _record(state="running", execution_attempt_count=2)

    assert may_claim(queued, now=NOW, max_attempts=3) is True
    assert may_claim(running, now=NOW, max_attempts=3) is True
    assert may_claim(_record(state="succeeded"), now=NOW, max_attempts=3) is False
    assert may_claim(_record(deadline_at=NOW), now=NOW, max_attempts=3) is False
    assert (
        may_claim(_record(state="running", execution_attempt_count=3), now=NOW, max_attempts=3)
        is False
    )


@pytest.mark.unit
def test_deadline_reason_depends_on_dispatch_confirmation_and_terminal_is_immutable() -> None:
    assert deadline_failure(_record(dispatch_state="unconfirmed")) == (
        "DISPATCH_UNCONFIRMED",
        "Smoke task dispatch was not confirmed before its deadline",
    )
    assert deadline_failure(_record(dispatch_state="published")) == (
        "WORKER_DEADLINE_EXCEEDED",
        "Smoke task did not complete before its deadline",
    )
    assert deadline_failure(_record(state="failed")) is None


@pytest.mark.unit
def test_deterministic_result_never_contains_request_payload() -> None:
    result = deterministic_result(_record())

    assert result == {"probe": "pong", "input_sha256": "a" * 64}
    assert "nonce" not in result


def _message() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "task_id": "11111111-1111-4111-8111-111111111111",
        "idempotency_key": "smoke-key-0001",
        "payload_checksum": "a" * 64,
        "correlation_id": "33333333-3333-4333-8333-333333333333",
        "environment_id": "f000-test",
        "tenant_id": "synthetic-tenant",
        "deadline_at": (NOW + timedelta(seconds=60)).isoformat(),
        "published_at": NOW.isoformat(),
    }


@pytest.mark.unit
def test_worker_claims_and_writes_one_effective_terminal_result() -> None:
    claimed = _record(
        state="running",
        dispatch_state="published",
        execution_token=UUID("11111111-1111-4111-8111-111111111111"),
        execution_attempt_count=1,
        row_version=2,
    )
    repository = MagicMock()
    repository.claim.return_value = ClaimSmokeRunResult("claimed", claimed)
    repository.complete_success.return_value = True
    handler = SmokeTaskHandler(repository, FixedClock(NOW), max_attempts=3, retention_hours=24)

    outcome = handler.execute(_message(), execution_token=claimed.id)

    assert outcome.status == "succeeded"
    assert outcome.effective_result is True
    repository.complete_success.assert_called_once()
    assert repository.complete_success.call_args.kwargs["expected_row_version"] == 2


@pytest.mark.unit
def test_worker_retries_transient_failure_then_materializes_exhaustion() -> None:
    retry_record = _record(
        state="running",
        dispatch_state="published",
        execution_token=UUID("11111111-1111-4111-8111-111111111111"),
        execution_attempt_count=1,
        row_version=2,
    )
    exhausted_record = _record(
        state="running",
        dispatch_state="published",
        execution_token=retry_record.id,
        execution_attempt_count=3,
        row_version=4,
    )
    repository = MagicMock()
    audit = MagicMock()
    processor = MagicMock(side_effect=TransientSmokeFailure())
    handler = SmokeTaskHandler(
        repository,
        FixedClock(NOW),
        max_attempts=3,
        retention_hours=24,
        processor=processor,
        audit=audit,
    )
    repository.claim.return_value = ClaimSmokeRunResult("claimed", retry_record)
    with pytest.raises(WorkerRetryRequested) as retry:
        handler.execute(_message(), execution_token=retry_record.id)
    assert retry.value.countdown == 1
    assert audit.execute.call_args.args[0].error_code == "WORKER_RETRY_REQUESTED"

    repository.claim.return_value = ClaimSmokeRunResult("claimed", exhausted_record)
    repository.complete_failure.return_value = True
    outcome = handler.execute(_message(), execution_token=retry_record.id)
    assert outcome.status == "failed"
    assert outcome.attempt == 3
    assert repository.complete_failure.call_args.kwargs["code"] == "WORKER_RETRY_EXHAUSTED"
    assert audit.execute.call_args.args[0].error_code == "WORKER_RETRY_EXHAUSTED"


@pytest.mark.unit
def test_invalid_late_and_duplicate_delivery_never_execute_payload() -> None:
    repository = MagicMock()
    processor = MagicMock()
    handler = SmokeTaskHandler(
        repository,
        FixedClock(NOW),
        max_attempts=3,
        retention_hours=24,
        processor=processor,
    )

    assert handler.execute({"bad": "message"}, execution_token=UUID(int=1)).status == "rejected"
    repository.claim.return_value = ClaimSmokeRunResult("terminal", _record(state="timed_out"))
    assert (
        handler.execute(
            _message(), execution_token=UUID("11111111-1111-4111-8111-111111111111")
        ).status
        == "terminal"
    )
    processor.assert_not_called()


@pytest.mark.unit
def test_startup_reconciliation_is_bounded_to_one_hundred_rows() -> None:
    repository = MagicMock()
    repository.reconcile_expired.return_value = 2
    reconcile = ReconcileExpiredSmokeRuns(
        repository, FixedClock(NOW), retention_hours=24, batch_limit=100
    )

    assert reconcile.execute() == 2
    repository.reconcile_expired.assert_called_once_with(
        now=NOW, retained_until=NOW + timedelta(hours=24), limit=100
    )
    with pytest.raises(ValueError):
        ReconcileExpiredSmokeRuns(repository, FixedClock(NOW), retention_hours=24, batch_limit=101)


def _row(**overrides: object) -> SmokeRun:
    values: dict[str, object] = {
        "id": UUID("11111111-1111-4111-8111-111111111111"),
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "environment_id": "f000-test",
        "tenant_id": "synthetic-tenant",
        "actor_id": "local-developer",
        "idempotency_key": "smoke-key-0001",
        "request_fingerprint": "a" * 64,
        "request_payload": {"probe": "ping"},
        "correlation_id": UUID("33333333-3333-4333-8333-333333333333"),
        "state": "queued",
        "dispatch_state": "pending",
        "dispatch_attempt_count": 0,
        "execution_attempt_count": 0,
        "execution_token": None,
        "deadline_at": NOW + timedelta(seconds=60),
        "result_payload": None,
        "error_code": None,
        "error_message": None,
        "retryable": None,
        "build_version": "0.1.0",
        "source_revision": "b" * 40,
        "created_at": NOW,
        "updated_at": NOW,
        "started_at": None,
        "completed_at": None,
        "retained_until": NOW + timedelta(hours=24),
        "row_version": 1,
    }
    values.update(overrides)
    return SmokeRun(**values)


def _sql_repository(row: SmokeRun) -> tuple[SqlSmokeRepository, MagicMock]:
    database = MagicMock()
    session = database.session.return_value.__enter__.return_value
    session.scalar.return_value = row
    return SqlSmokeRepository(database), session


@pytest.mark.unit
def test_sql_repository_inserts_reads_dispatches_and_claims_atomically() -> None:
    row = _row()
    repository, session = _sql_repository(row)
    new_run = NewSmokeRun(
        id=row.id,
        environment_id=row.environment_id,
        tenant_id=row.tenant_id,
        actor_id=row.actor_id,
        idempotency_key=row.idempotency_key,
        request_fingerprint=row.request_fingerprint,
        request_payload=row.request_payload,
        correlation_id=row.correlation_id,
        deadline_at=row.deadline_at,
        retained_until=row.retained_until,
        build_version=row.build_version,
        source_revision=row.source_revision,
        created_at=row.created_at,
    )

    inserted = repository.insert_or_fetch(new_run)
    assert inserted.created is True
    assert inserted.record.id == row.id
    session.add.assert_called_once()

    fetched = repository.get_scoped(
        run_id=row.id,
        environment_id=row.environment_id,
        tenant_id=row.tenant_id,
        actor_id=row.actor_id,
    )
    assert fetched is not None and fetched.request_payload == {"probe": "ping"}

    dispatched = repository.record_dispatch(run_id=row.id, attempts=2, confirmed=True, now=NOW)
    assert dispatched.dispatch_state == "published"
    assert dispatched.dispatch_attempt_count == 2

    row.state = "running"
    running_version = row.row_version
    repository.record_dispatch(run_id=row.id, attempts=1, confirmed=True, now=NOW)
    assert row.row_version == running_version
    row.state = "queued"

    claimed = repository.claim(
        run_id=row.id,
        execution_token=row.id,
        environment_id=row.environment_id,
        tenant_id=row.tenant_id,
        payload_checksum=row.request_fingerprint,
        now=NOW,
        max_attempts=3,
        redelivery_after_seconds=30,
    )
    assert claimed is not None and claimed.outcome == "claimed"
    assert claimed.record.execution_attempt_count == 1
    assert claimed.record.row_version == 3

    conflicting = repository.claim(
        run_id=row.id,
        execution_token=UUID("99999999-9999-4999-8999-999999999999"),
        environment_id=row.environment_id,
        tenant_id=row.tenant_id,
        payload_checksum=row.request_fingerprint,
        now=NOW,
        max_attempts=3,
        redelivery_after_seconds=30,
    )
    assert conflicting is not None and conflicting.outcome == "conflict"


@pytest.mark.unit
def test_sql_repository_materializes_attempt_and_deadline_terminal_states() -> None:
    expired = _row(deadline_at=NOW)
    repository, session = _sql_repository(expired)
    claim = repository.claim(
        run_id=expired.id,
        execution_token=expired.id,
        environment_id=expired.environment_id,
        tenant_id=expired.tenant_id,
        payload_checksum=expired.request_fingerprint,
        now=NOW,
        max_attempts=3,
        redelivery_after_seconds=30,
    )
    assert claim is not None and claim.outcome == "expired"
    assert claim.record.state == "timed_out"
    assert claim.record.error_code == "WORKER_DEADLINE_EXCEEDED"

    exhausted = _row(
        state="running",
        execution_token=UUID("11111111-1111-4111-8111-111111111111"),
        execution_attempt_count=3,
        started_at=NOW,
    )
    session.scalar.return_value = exhausted
    claim = repository.claim(
        run_id=exhausted.id,
        execution_token=exhausted.id,
        environment_id=exhausted.environment_id,
        tenant_id=exhausted.tenant_id,
        payload_checksum=exhausted.request_fingerprint,
        now=NOW,
        max_attempts=3,
        redelivery_after_seconds=30,
    )
    assert claim is not None and claim.outcome == "exhausted"
    assert claim.record.state == "failed"
    assert claim.record.error_code == "WORKER_RETRY_EXHAUSTED"


@pytest.mark.unit
def test_sql_repository_terminal_cas_timeout_and_reconciliation_are_bounded() -> None:
    active = _row(deadline_at=NOW)
    repository, session = _sql_repository(active)
    session.execute.return_value.rowcount = 1
    assert repository.complete_success(
        run_id=active.id,
        execution_token=active.id,
        expected_row_version=1,
        result={"probe": "pong", "input_sha256": "a" * 64},
        now=NOW,
        retained_until=NOW + timedelta(hours=24),
    )
    assert repository.complete_failure(
        run_id=active.id,
        execution_token=active.id,
        expected_row_version=1,
        code="WORKER_EXECUTION_FAILED",
        message="Smoke task execution failed",
        retryable=False,
        now=NOW,
        retained_until=NOW + timedelta(hours=24),
    )

    timed_out = repository.materialize_timeout_scoped(
        run_id=active.id,
        environment_id=active.environment_id,
        tenant_id=active.tenant_id,
        actor_id=active.actor_id,
        now=NOW,
        retained_until=NOW + timedelta(hours=24),
    )
    assert timed_out is not None and timed_out.state == "timed_out"

    first = _row(deadline_at=NOW)
    second = _row(
        id=UUID("22222222-2222-4222-8222-222222222222"),
        dispatch_state="unconfirmed",
        deadline_at=NOW,
    )
    session.scalars.return_value = [first, second]
    assert (
        repository.reconcile_expired(now=NOW, retained_until=NOW + timedelta(hours=24), limit=100)
        == 2
    )
    assert first.error_code == "WORKER_DEADLINE_EXCEEDED"
    assert second.error_code == "DISPATCH_UNCONFIRMED"
    with pytest.raises(ValueError):
        repository.reconcile_expired(now=NOW, retained_until=NOW + timedelta(hours=24), limit=101)
