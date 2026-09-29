"""PENDING F008 command is claimed and published to a fake broker."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.domain.outbox import Layer2OutboxState
from data_platform.layer2.workers.dispatch_outbox_task import DispatchLayer2OutboxHandler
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
def test_pending_command_is_claimed_and_sent_on_fake_broker() -> None:
    store = MemoryIntakeStore()
    IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    ).execute(valid_published_event())
    assert store.outbox[0]["state"] == Layer2OutboxState.PENDING.value
    publisher = RecordingPublisher()
    dispatcher = DispatchLayer2Outbox(store, publisher, FixedClock(NOW))
    outcome = DispatchLayer2OutboxHandler(dispatcher).execute(
        {"tenant_id": TENANT, "run_id": str(next(iter(store.runs)))}
    )

    assert outcome["state"] == Layer2OutboxState.SENT.value
    assert outcome["published"] is True
    assert len(publisher.sent) == 1
    assert publisher.sent[0].run_id == next(iter(store.runs))
    assert publisher.sent[0].command_id == store.outbox[0]["command_id"]
    assert store.outbox[0]["state"] == Layer2OutboxState.SENT.value
    second = dispatcher.execute(TENANT, next(iter(store.runs)))
    assert second.published is False
    assert len(publisher.sent) == 1
    assert len(store.outbox) == 1
    assert store.source_adapter_calls == 0
