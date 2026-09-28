"""US3: unsupported processor is policy BLOCKED, not a malformed contract."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.event_contract import validate_published_event_payload
from data_platform.layer2.domain.routing import route_intake
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_plan_document, valid_published_event


@pytest.mark.unit
def test_document_extraction_only_is_unsupported_not_malformed() -> None:
    plan = valid_plan_document()
    object.__setattr__(plan, "recommended_processors", ("DOCUMENT_EXTRACTION",))
    with pytest.raises(Layer2Error) as error:
        route_intake(plan, intake_policy())
    assert error.value.code == Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED
    assert error.value.code != Layer2ErrorCode.L2_CONTRACT_INVALID
    validate_published_event_payload(valid_published_event())


@pytest.mark.unit
def test_ingest_unsupported_processor_queues_nothing() -> None:
    store = MemoryIntakeStore()
    plan = valid_plan_document()
    object.__setattr__(plan, "recommended_processors", ("DOCUMENT_EXTRACTION",))
    use_case = IngestPublishedAsset(
        store, FakePlanReader(plan), intake_policy(), FixedClock(NOW)
    )
    with pytest.raises(Layer2Error) as error:
        use_case.execute(valid_published_event())
    assert error.value.code == Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED
    run = next(iter(store.runs.values()))
    assert run["status"] == ProcessingRunStatus.BLOCKED.value
    assert run["error_code"] == Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED
    assert len(store.outbox) == 0
    assert len(store.snapshots) == 0
    assert store.source_adapter_calls == 0
