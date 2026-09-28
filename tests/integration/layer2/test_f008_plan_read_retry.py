"""US4 AC-011: first plan read 503, then success creates one run."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FlakyPlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_plan_document, valid_published_event


class _ServiceUnavailable(Exception):
    status_code = 503


@pytest.mark.integration
def test_transient_503_then_success_creates_one_queued_run() -> None:
    store = MemoryIntakeStore()
    reader = FlakyPlanReader(
        valid_plan_document(), failures=1, error=_ServiceUnavailable()
    )
    use_case = IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW))
    event = valid_published_event()

    with pytest.raises(Layer2Error) as first:
        use_case.execute(event)
    assert first.value.code == Layer2ErrorCode.L2_PLAN_READ_UNAVAILABLE
    assert first.value.retryable is True
    assert len(store.runs) == 0

    result = use_case.execute(event)

    assert result.status is ProcessingRunStatus.QUEUED
    assert result.created is True
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1
    assert reader.calls == 2
    assert next(iter(store.inbox.values()))["attempt_count"] == 2
    assert store.source_adapter_calls == 0
