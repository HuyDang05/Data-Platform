"""Crash after broker publish does not create a second logical command."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.domain.outbox import Layer2OutboxState
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)
from unit.layer2.test_f009_outbox_dispatch import RecordingPublisher


@pytest.mark.integration
def test_crash_after_publish_redelivers_same_command() -> None:
    store = MemoryIntakeStore()
    IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    ).execute(valid_published_event())
    publisher = RecordingPublisher()
    dispatcher = DispatchLayer2Outbox(store, publisher, FixedClock(NOW))
    store.crash_before_sent = True
    with pytest.raises(RuntimeError, match="crash-after-publish"):
        dispatcher.execute(TENANT, next(iter(store.runs)))

    assert store.outbox[0]["state"] == Layer2OutboxState.CLAIMED.value
    assert len(publisher.sent) == 1
    command_id = store.outbox[0]["command_id"]

    recovered = dispatcher.execute(TENANT, next(iter(store.runs)))

    assert recovered.published is True
    assert recovered.state == Layer2OutboxState.SENT.value
    assert recovered.command_id == command_id
    assert len(store.outbox) == 1
    assert len(store.runs) == 1
    assert [task.command_id for task in publisher.sent] == [command_id, command_id]
    assert store.source_adapter_calls == 0
