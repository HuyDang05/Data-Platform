"""E2E F009-AC-001 / AC-002: pending command dispatched once; duplicate is the same command."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.v1.run import Layer2IntakeTaskV1
from data_platform.layer2.domain.outbox import Layer2OutboxState
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from data_platform.layer2.workers.intake_task import IntakePublishedAssetHandler
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    CORRELATION,
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)
from unit.layer2.test_f009_outbox_dispatch import RecordingPublisher


def _message() -> dict[str, object]:
    return Layer2IntakeTaskV1(
        tenant_id=TENANT,
        correlation_id=CORRELATION,
        published_at=datetime(2026, 9, 28, 8, 0, tzinfo=UTC),
        event=valid_published_event(),
    ).model_dump(mode="json")


def _handler(
    store: MemoryIntakeStore, publisher: RecordingPublisher
) -> IntakePublishedAssetHandler:
    return IntakePublishedAssetHandler(
        IngestPublishedAsset(
            store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
        ),
        dispatcher=DispatchLayer2Outbox(store, publisher, FixedClock(NOW)),
    )


@pytest.mark.e2e
def test_ac001_pending_command_is_sent_with_reference_only_task() -> None:
    store = MemoryIntakeStore()
    publisher = RecordingPublisher()
    outcome = _handler(store, publisher).execute(_message())

    assert outcome["status"] == ProcessingRunStatus.QUEUED.value
    assert store.outbox[0]["state"] == Layer2OutboxState.SENT.value
    assert len(publisher.sent) == 1
    task = publisher.sent[0]
    dumped = task.model_dump(mode="json")
    assert dumped["operation"] == "structured_processing"
    assert "sql" not in dumped
    assert "credential" not in dumped
    assert store.source_adapter_calls == 0


@pytest.mark.e2e
def test_ac002_duplicate_dispatch_keeps_one_logical_command() -> None:
    store = MemoryIntakeStore()
    publisher = RecordingPublisher()
    handler = _handler(store, publisher)
    first = handler.execute(_message())
    second = handler.execute(_message())

    assert first["run_id"] == second["run_id"]
    assert len(store.runs) == 1
    assert len(store.outbox) == 1
    assert store.outbox[0]["state"] == Layer2OutboxState.SENT.value
    assert len(publisher.sent) == 1
    assert publisher.sent[0].command_id == store.outbox[0]["command_id"]
    assert store.source_adapter_calls == 0
