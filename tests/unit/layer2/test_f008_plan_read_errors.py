"""US4: classify transient vs permanent ProcessingPlan reads."""

from __future__ import annotations

import pytest

from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.infrastructure.layer1.plan_reader import (
    ViewBackedProcessingPlanReader,
    classify_plan_read_error,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FlakyPlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    NOW,
    PLAN_ID,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)


class _HttpError(Exception):
    def __init__(self, status_code: int) -> None:
        super().__init__("upstream")
        self.status_code = status_code


@pytest.mark.unit
def test_timeout_and_503_are_retryable_unavailable() -> None:
    timeout = classify_plan_read_error(TimeoutError())
    busy = classify_plan_read_error(_HttpError(503))
    assert timeout.code == Layer2ErrorCode.L2_PLAN_READ_UNAVAILABLE
    assert timeout.retryable is True
    assert busy.retryable is True
    assert "upstream" not in timeout.message


@pytest.mark.unit
def test_404_401_403_are_permanent_not_found() -> None:
    for status in (401, 403, 404):
        error = classify_plan_read_error(_HttpError(status))
        assert error.code == Layer2ErrorCode.L2_PLAN_NOT_FOUND
        assert error.retryable is False


@pytest.mark.unit
def test_resource_not_found_and_contract_errors_are_permanent() -> None:
    missing = classify_plan_read_error(ResourceNotFoundError())
    contract = classify_plan_read_error(ValueError("invalid view"))
    assert missing.code == Layer2ErrorCode.L2_PLAN_NOT_FOUND
    assert missing.retryable is False
    assert contract.code == Layer2ErrorCode.L2_CONTRACT_INVALID
    assert contract.retryable is False


@pytest.mark.unit
def test_view_reader_maps_timeout_without_leaking_details() -> None:
    def fetch(_tenant: str, _plan_id: object, _version: int) -> None:
        raise TimeoutError("secret-endpoint.internal/plans")

    reader = ViewBackedProcessingPlanReader(fetch)
    with pytest.raises(Layer2Error) as error:
        reader.read(TENANT, PLAN_ID, version=1)
    assert error.value.retryable is True
    assert "secret-endpoint" not in error.value.message


@pytest.mark.unit
def test_ingest_does_not_queue_on_first_transient_read() -> None:
    store = MemoryIntakeStore()
    reader = FlakyPlanReader(valid_plan_document(), failures=1, error=TimeoutError())
    with pytest.raises(Layer2Error) as error:
        IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW)).execute(
            valid_published_event()
        )
    assert error.value.retryable is True
    assert len(store.runs) == 0
    inbox = next(iter(store.inbox.values()))
    assert inbox["attempt_count"] == 1
    assert inbox["status"] == "RECEIVED"


@pytest.mark.unit
def test_transient_read_exhaustion_is_failed_and_not_retryable() -> None:
    store = MemoryIntakeStore()
    reader = FlakyPlanReader(valid_plan_document(), failures=5, error=TimeoutError())
    use_case = IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW))
    event = valid_published_event()
    with pytest.raises(Layer2Error) as first:
        use_case.execute(event)
    assert first.value.retryable is True
    with pytest.raises(Layer2Error) as exhausted:
        use_case.execute(event)
    assert exhausted.value.retryable is False
    assert exhausted.value.code == Layer2ErrorCode.L2_PLAN_READ_UNAVAILABLE
    assert next(iter(store.inbox.values()))["status"] == "FAILED"
    assert len(store.runs) == 0
    assert reader.calls == 2
