"""US1 valid-sql-ready intake with a fake plan reader and no connectors."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    CORRELATION,
    NOW,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)


@pytest.mark.integration
def test_valid_sql_ready_creates_one_queued_run_and_snapshot() -> None:
    store = MemoryIntakeStore()
    reader = FakePlanReader(valid_plan_document())
    result = IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW)).execute(
        valid_published_event()
    )

    assert result.status is ProcessingRunStatus.QUEUED
    assert result.correlation_id == CORRELATION
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert store.source_adapter_calls == 0
    assert reader.calls == 1
    assert store.outbox[0]["command_type"] == "enqueue_structured_extraction"
    assert store.outbox[0]["state"] == "PENDING"
