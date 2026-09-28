"""US2 sequential and concurrent unique intake."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_plan_document, valid_published_event


def _use_case(store: MemoryIntakeStore) -> IngestPublishedAsset:
    return IngestPublishedAsset(
        store,
        FakePlanReader(valid_plan_document()),
        intake_policy(),
        FixedClock(NOW),
    )


@pytest.mark.integration
def test_sequential_redelivery_is_exactly_once_effective() -> None:
    store = MemoryIntakeStore()
    use_case = _use_case(store)
    first = use_case.execute(valid_published_event())
    second = use_case.execute(valid_published_event())

    assert first.status is ProcessingRunStatus.QUEUED
    assert second.run_id == first.run_id
    assert second.inbox_status is InboxStatus.DEDUPLICATED
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1
    assert store.source_adapter_calls == 0


@pytest.mark.integration
def test_concurrent_same_event_unique_conflict_yields_one_run() -> None:
    store = MemoryIntakeStore()
    use_case = _use_case(store)
    payload = valid_published_event()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: use_case.execute(payload), range(2)))

    run_ids = {item.run_id for item in results}
    assert len(run_ids) == 1
    assert all(item.status is ProcessingRunStatus.QUEUED for item in results)
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1


@pytest.mark.integration
def test_concurrent_semantic_unique_conflict_yields_one_run() -> None:
    store = MemoryIntakeStore()
    use_case = _use_case(store)
    first_event = valid_published_event()
    second_event = valid_published_event()
    second_event["event_id"] = str(uuid4())

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(use_case.execute, (first_event, second_event)))

    assert {item.run_id for item in results} == {results[0].run_id}
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1
    assert len(store.inbox) == 2
