"""E2E AC-001: public published event → QUEUED run, same correlation, 0 extractors."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.v1.run import Layer2IntakeTaskV1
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


@pytest.mark.e2e
def test_ac001_valid_sql_ready_worker_queues_one_run() -> None:
    store = MemoryIntakeStore()
    use_case = IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    )
    message = Layer2IntakeTaskV1(
        tenant_id=TENANT,
        correlation_id=CORRELATION,
        published_at=datetime(2026, 9, 28, 8, 0, tzinfo=UTC),
        event=valid_published_event(),
    )
    outcome = IntakePublishedAssetHandler(use_case).execute(message.model_dump(mode="json"))

    assert outcome["status"] == ProcessingRunStatus.QUEUED.value
    assert outcome["correlation_id"] == str(CORRELATION)
    assert outcome["effective_result"] is True
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert store.source_adapter_calls == 0
