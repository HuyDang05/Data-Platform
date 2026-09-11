"""Canonical request fingerprint and scoped idempotency tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.foundation.application.ports.smoke import (
    InsertSmokeRunResult,
    PublishOutcome,
    SmokeRunRecord,
)
from data_platform.foundation.application.use_cases.smoke import (
    SmokeAccessContext,
    SubmitSmoke,
    canonical_request_fingerprint,
)
from data_platform.foundation.contracts.smoke import SmokePayload, SmokeRunRequest
from data_platform.foundation.infrastructure.queue.smoke_publisher import BoundedSmokePublisher
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import FixedClock
from data_platform.shared.kernel.errors import PlatformError

NOW = datetime(2026, 9, 10, 12, 0, tzinfo=UTC)
RUN_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def _build() -> ApplicationBuild:
    return ApplicationBuild(
        application_name="data-platform",
        application_version="0.1.0",
        source_revision="b" * 40,
        built_at=NOW,
        supported_migration_heads=frozenset({"f000_0001"}),
    )


def _record(request: SmokeRunRequest, *, dispatch_state: str = "pending") -> SmokeRunRecord:
    return SmokeRunRecord(
        id=RUN_ID,
        schema_version="1.0",
        producer="data-platform-api",
        environment_id="f000-test",
        tenant_id="synthetic-tenant",
        actor_id="local-developer",
        idempotency_key="safe-key:0001",
        request_fingerprint=canonical_request_fingerprint(request),
        request_payload=request.payload.model_dump(mode="json"),
        correlation_id=UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
        state="queued",
        dispatch_state=dispatch_state,
        dispatch_attempt_count=1 if dispatch_state == "published" else 0,
        execution_attempt_count=0,
        execution_token=None,
        deadline_at=NOW + timedelta(seconds=60),
        result_payload=None,
        error_code=None,
        error_message=None,
        retryable=None,
        build_version="0.1.0",
        source_revision="b" * 40,
        created_at=NOW,
        updated_at=NOW,
        started_at=None,
        completed_at=None,
        retained_until=NOW + timedelta(hours=24),
        row_version=1,
    )


@pytest.mark.unit
def test_canonical_json_fingerprint_is_stable_and_payload_sensitive() -> None:
    request = SmokeRunRequest(
        schema_version="1.0",
        producer="contract-test",
        payload=SmokePayload(probe="ping", nonce=UUID("11111111-1111-4111-8111-111111111111")),
    )
    same = SmokeRunRequest.model_validate(
        {
            "payload": {"nonce": str(request.payload.nonce), "probe": "ping"},
            "producer": "contract-test",
            "schema_version": "1.0",
        }
    )
    different = request.model_copy(
        update={
            "payload": SmokePayload(
                probe="ping", nonce=UUID("22222222-2222-4222-8222-222222222222")
            )
        }
    )

    assert canonical_request_fingerprint(request) == canonical_request_fingerprint(same)
    assert canonical_request_fingerprint(request) != canonical_request_fingerprint(different)
    assert len(canonical_request_fingerprint(request)) == 64


@pytest.mark.unit
def test_idempotency_key_contract_rejects_unsafe_or_short_values() -> None:
    from data_platform.foundation.contracts.smoke import IdempotencyKey

    assert IdempotencyKey(value="safe-key:0001").value == "safe-key:0001"
    with pytest.raises(ValueError):
        IdempotencyKey(value="short")
    with pytest.raises(ValueError):
        IdempotencyKey(value="unsafe key value")


@pytest.mark.unit
def test_submit_commits_before_publish_and_same_payload_reuses_logical_run() -> None:
    request = SmokeRunRequest(
        schema_version="1.0",
        producer="contract-test",
        payload=SmokePayload(probe="ping", nonce=UUID("11111111-1111-4111-8111-111111111111")),
    )
    pending = _record(request)
    published = _record(request, dispatch_state="published")
    repository = MagicMock()
    repository.insert_or_fetch.side_effect = [
        InsertSmokeRunResult(pending, True),
        InsertSmokeRunResult(published, False),
    ]
    repository.record_dispatch.return_value = published
    publisher = MagicMock()
    publisher.publish.return_value = PublishOutcome(confirmed=True, attempts=1)
    submit = SubmitSmoke(
        repository,
        publisher,
        FixedClock(NOW),
        _build(),
        deadline_seconds=60,
        retention_hours=24,
        id_factory=lambda: RUN_ID,
    )
    context = SmokeAccessContext(
        "f000-test",
        "synthetic-tenant",
        "local-developer",
        UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
    )

    first = submit.execute(request, idempotency_key="safe-key:0001", context=context)
    second = submit.execute(request, idempotency_key="safe-key:0001", context=context)

    assert first.created is True
    assert second.created is False
    assert first.run.task_id == second.run.task_id == RUN_ID
    assert publisher.publish.call_count == 1
    inserted = repository.insert_or_fetch.call_args_list[0].args[0]
    assert (inserted.environment_id, inserted.tenant_id, inserted.actor_id) == (
        "f000-test",
        "synthetic-tenant",
        "local-developer",
    )


@pytest.mark.unit
def test_same_key_different_payload_conflicts_without_publish() -> None:
    accepted = SmokeRunRequest(
        schema_version="1.0",
        producer="contract-test",
        payload=SmokePayload(probe="ping", nonce=UUID("11111111-1111-4111-8111-111111111111")),
    )
    conflicting = accepted.model_copy(
        update={
            "payload": SmokePayload(
                probe="ping", nonce=UUID("22222222-2222-4222-8222-222222222222")
            )
        }
    )
    repository = MagicMock()
    repository.insert_or_fetch.return_value = InsertSmokeRunResult(_record(accepted), False)
    publisher = MagicMock()
    submit = SubmitSmoke(
        repository,
        publisher,
        FixedClock(NOW),
        _build(),
        deadline_seconds=60,
        retention_hours=24,
    )
    context = SmokeAccessContext("f000-test", "synthetic-tenant", "local-developer", UUID(int=3))

    with pytest.raises(PlatformError) as caught:
        submit.execute(conflicting, idempotency_key="safe-key:0001", context=context)

    assert caught.value.code == "IDEMPOTENCY_CONFLICT"
    publisher.publish.assert_not_called()


@pytest.mark.unit
def test_unconfirmed_publish_is_durable_and_returns_safe_recovery_reference() -> None:
    request = SmokeRunRequest(
        schema_version="1.0",
        producer="contract-test",
        payload=SmokePayload(probe="ping", nonce=UUID("11111111-1111-4111-8111-111111111111")),
    )
    pending = _record(request)
    unconfirmed = _record(request, dispatch_state="unconfirmed")
    repository = MagicMock()
    repository.insert_or_fetch.return_value = InsertSmokeRunResult(pending, True)
    repository.record_dispatch.return_value = unconfirmed
    publisher = MagicMock()
    publisher.publish.return_value = PublishOutcome(confirmed=False, attempts=3)
    submit = SubmitSmoke(
        repository,
        publisher,
        FixedClock(NOW),
        _build(),
        deadline_seconds=60,
        retention_hours=24,
    )

    with pytest.raises(PlatformError) as caught:
        submit.execute(
            request,
            idempotency_key="safe-key:0001",
            context=SmokeAccessContext(
                "f000-test", "synthetic-tenant", "local-developer", UUID(int=3)
            ),
        )

    assert caught.value.code == "PUBLISH_UNCONFIRMED"
    assert caught.value.details == {
        "dependency": "broker",
        "task_id": str(RUN_ID),
        "status_url": f"/api/v1/smoke-runs/{RUN_ID}",
    }
    repository.record_dispatch.assert_called_once_with(
        run_id=RUN_ID, attempts=3, confirmed=False, now=NOW
    )


@pytest.mark.unit
def test_bounded_publisher_uses_logical_id_and_one_two_second_backoff() -> None:
    app = MagicMock()
    app.send_task.side_effect = [ConnectionError(), TimeoutError(), object()]
    sleeps: list[float] = []
    ticks = iter((0.0, 0.0, 0.1, 1.1, 1.2, 3.2))
    publisher = BoundedSmokePublisher(
        app,
        FixedClock(NOW),
        timeout_seconds=5,
        monotonic=lambda: next(ticks),
        sleep=sleeps.append,
    )
    message = {
        "deadline_at": (NOW + timedelta(seconds=60)).isoformat(),
        "schema_version": "1.0",
    }

    outcome = publisher.publish(message, task_id=RUN_ID)

    assert outcome == PublishOutcome(confirmed=True, attempts=3)
    assert sleeps == [1.0, 2.0]
    assert all(call.kwargs["task_id"] == str(RUN_ID) for call in app.send_task.call_args_list)
    assert all(call.kwargs["ignore_result"] is True for call in app.send_task.call_args_list)


@pytest.mark.unit
def test_publisher_stops_after_three_failures_and_validates_budgets() -> None:
    app = MagicMock()
    app.send_task.side_effect = ConnectionError()
    publisher = BoundedSmokePublisher(
        app,
        FixedClock(NOW),
        timeout_seconds=5,
        monotonic=lambda: 0.0,
        sleep=lambda _: None,
    )
    outcome = publisher.publish(
        {"deadline_at": (NOW + timedelta(seconds=60)).isoformat()}, task_id=RUN_ID
    )

    assert outcome == PublishOutcome(confirmed=False, attempts=3)
    with pytest.raises(ValueError):
        BoundedSmokePublisher(app, FixedClock(NOW), timeout_seconds=6)
    with pytest.raises(ValueError):
        BoundedSmokePublisher(app, FixedClock(NOW), timeout_seconds=5, max_attempts=4)
