"""E2E AC-011 / AC-012: transient recovery vs permanent plan-read miss."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.contracts.v1.run import Layer2IntakeTaskV1
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.layer2.workers.intake_task import IntakePublishedAssetHandler
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, FlakyPlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    CORRELATION,
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)


def _message() -> dict[str, object]:
    return Layer2IntakeTaskV1(
        tenant_id=TENANT,
        correlation_id=CORRELATION,
        published_at=datetime(2026, 9, 28, 8, 0, tzinfo=UTC),
        event=valid_published_event(),
    ).model_dump(mode="json")


@pytest.mark.e2e
def test_ac011_transient_timeout_then_one_queued_run() -> None:
    store = MemoryIntakeStore()
    reader = FlakyPlanReader(valid_plan_document(), failures=1, error=TimeoutError())
    handler = IntakePublishedAssetHandler(
        IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW))
    )
    message = _message()
    with pytest.raises(Layer2Error) as first:
        handler.execute(message)
    assert first.value.retryable is True
    outcome = handler.execute(message)
    assert outcome["status"] == ProcessingRunStatus.QUEUED.value
    assert outcome["correlation_id"] == str(CORRELATION)
    assert len(store.runs) == 1
    assert reader.calls == 2
    assert store.source_adapter_calls == 0


@pytest.mark.e2e
def test_ac012_plan_not_found_is_permanent_and_redacted() -> None:
    store = MemoryIntakeStore()
    reader = FakePlanReader(None)
    handler = IntakePublishedAssetHandler(
        IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW))
    )
    message = _message()
    with pytest.raises(Layer2Error) as error:
        handler.execute(message)
    assert error.value.code == Layer2ErrorCode.L2_PLAN_NOT_FOUND
    assert error.value.retryable is False
    assert "http" not in error.value.message.lower()
    assert next(iter(store.inbox.values()))["status"] == InboxStatus.FAILED.value
    with pytest.raises(Layer2Error):
        handler.execute(message)
    assert reader.calls == 1
    assert len(store.runs) == 0
