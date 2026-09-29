"""Outbox claim transitions: SENT, FAILED, DEAD_LETTER."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.v1.structured_task import Layer2StructuredProcessingTaskV1
from data_platform.layer2.domain.outbox import Layer2OutboxState, apply_layer2_outbox_transition
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)


class RecordingPublisher:
    def __init__(self) -> None:
        self.sent: list[Layer2StructuredProcessingTaskV1] = []
        self.fail = False

    def publish(self, task: Layer2StructuredProcessingTaskV1) -> None:
        if self.fail:
            raise ConnectionError("broker unavailable")
        self.sent.append(task)


def _queued_store() -> MemoryIntakeStore:
    store = MemoryIntakeStore()
    IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    ).execute(valid_published_event())
    return store


@pytest.mark.unit
def test_sent_cannot_transition_to_claimed() -> None:
    with pytest.raises(ValueError, match="illegal Layer 2 outbox"):
        apply_layer2_outbox_transition(
            Layer2OutboxState.SENT.value, Layer2OutboxState.CLAIMED.value
        )


@pytest.mark.unit
def test_claim_pending_publishes_reference_task_and_marks_sent() -> None:
    store = _queued_store()
    publisher = RecordingPublisher()
    result = DispatchLayer2Outbox(store, publisher, FixedClock(NOW)).execute(
        TENANT, next(iter(store.runs))
    )

    assert result.published is True
    assert result.state == Layer2OutboxState.SENT.value
    assert len(publisher.sent) == 1
    task = publisher.sent[0]
    assert task.operation == "structured_processing"
    assert store.outbox[0]["state"] == Layer2OutboxState.SENT.value
    dumped = task.model_dump()
    assert "sql" not in dumped
    assert "password" not in dumped
    assert store.source_adapter_calls == 0


@pytest.mark.unit
def test_publish_failure_marks_failed() -> None:
    store = _queued_store()
    publisher = RecordingPublisher()
    publisher.fail = True
    result = DispatchLayer2Outbox(store, publisher, FixedClock(NOW), max_attempts=3).execute(
        TENANT, next(iter(store.runs))
    )

    assert result.published is False
    assert result.state == Layer2OutboxState.FAILED.value
    assert store.outbox[0]["state"] == Layer2OutboxState.FAILED.value
    assert store.outbox[0]["last_error_code"] == "L2_INTERNAL_ERROR"
    assert int(store.outbox[0]["attempt_count"]) == 1


@pytest.mark.unit
def test_exhausted_failures_mark_dead_letter() -> None:
    store = _queued_store()
    publisher = RecordingPublisher()
    publisher.fail = True
    dispatcher = DispatchLayer2Outbox(store, publisher, FixedClock(NOW), max_attempts=1)
    result = dispatcher.execute(TENANT, next(iter(store.runs)))

    assert result.state == Layer2OutboxState.DEAD_LETTER.value
    assert store.outbox[0]["state"] == Layer2OutboxState.DEAD_LETTER.value
    assert result.published is False
