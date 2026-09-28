"""US4 AC-012: missing plan is permanent; no blind retry."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.run_states import InboxStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_published_event


@pytest.mark.integration
def test_plan_not_found_does_not_retry_or_queue() -> None:
    store = MemoryIntakeStore()
    reader = FakePlanReader(None)
    use_case = IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW))
    event = valid_published_event()

    with pytest.raises(Layer2Error) as first:
        use_case.execute(event)
    assert first.value.code == Layer2ErrorCode.L2_PLAN_NOT_FOUND
    assert first.value.retryable is False
    assert len(store.runs) == 0
    inbox = next(iter(store.inbox.values()))
    assert inbox["status"] == InboxStatus.FAILED.value
    assert inbox["error_code"] == Layer2ErrorCode.L2_PLAN_NOT_FOUND

    with pytest.raises(Layer2Error) as second:
        use_case.execute(event)
    assert second.value.code == Layer2ErrorCode.L2_PLAN_NOT_FOUND
    assert reader.calls == 1
    assert len(store.outbox) == 0
    assert store.source_adapter_calls == 0
