"""US2 AC-016: commit succeeded; redelivery before ack returns the same run."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_plan_document, valid_published_event


@pytest.mark.integration
def test_crash_after_commit_before_ack_redelivers_existing_run() -> None:
    store = MemoryIntakeStore()
    reader = FakePlanReader(valid_plan_document())
    use_case = IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW))
    committed = use_case.execute(valid_published_event())
    assert committed.created is True
    assert committed.status is ProcessingRunStatus.QUEUED

    # Broker never acked; durable rows already exist.
    recovered = use_case.execute(valid_published_event())

    assert recovered.created is False
    assert recovered.run_id == committed.run_id
    assert recovered.snapshot_id == committed.snapshot_id
    assert recovered.inbox_status is InboxStatus.DEDUPLICATED
    assert reader.calls == 1
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1
    assert store.source_adapter_calls == 0
