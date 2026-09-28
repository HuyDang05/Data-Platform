"""US3 fail-closed gold fixtures: 0 queue, 0 source adapter."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_plan_document, valid_published_event


def _execute(event: dict[str, object], plan: object) -> tuple[MemoryIntakeStore, FakePlanReader]:
    store = MemoryIntakeStore()
    reader = FakePlanReader(plan)
    use_case = IngestPublishedAsset(store, reader, intake_policy(), FixedClock(NOW))
    with pytest.raises(Layer2Error):
        use_case.execute(event)
    return store, reader


@pytest.mark.integration
def test_unsupported_event_version_rejects_without_run() -> None:
    event = valid_published_event()
    event["schema_version"] = "2.0"
    store = MemoryIntakeStore()
    with pytest.raises(Layer2Error) as error:
        IngestPublishedAsset(
            store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
        ).execute(event)
    assert error.value.code == Layer2ErrorCode.L2_SCHEMA_VERSION_UNSUPPORTED
    assert len(store.runs) == 0
    assert len(store.outbox) == 0
    assert next(iter(store.inbox.values()))["status"] == InboxStatus.REJECTED.value
    assert store.source_adapter_calls == 0


@pytest.mark.integration
def test_extra_event_field_rejects_without_source_access() -> None:
    event = valid_published_event()
    event["plan_fingerprint"] = "a" * 64
    store = MemoryIntakeStore()
    with pytest.raises(Layer2Error) as error:
        IngestPublishedAsset(
            store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
        ).execute(event)
    assert error.value.code == Layer2ErrorCode.L2_CONTRACT_INVALID
    assert len(store.runs) == 0
    assert store.source_adapter_calls == 0


@pytest.mark.integration
@pytest.mark.parametrize(
    ("status", "code"),
    [
        ("BLOCKED", Layer2ErrorCode.L2_PLAN_NOT_READY),
        ("STALE", Layer2ErrorCode.L2_PLAN_NOT_READY),
        ("SUPERSEDED", Layer2ErrorCode.L2_PLAN_NOT_READY),
    ],
)
def test_plan_lifecycle_does_not_queue_or_choose_newer(
    status: str, code: Layer2ErrorCode
) -> None:
    plan = valid_plan_document()
    object.__setattr__(plan, "status", status)
    event = valid_published_event()
    store, reader = _execute(event, plan)
    run = next(iter(store.runs.values()))
    assert reader.requested_version == event["processing_plan_version"]
    assert run["status"] == ProcessingRunStatus.BLOCKED.value
    assert run["error_code"] == code
    assert len(store.outbox) == 0
    assert store.source_adapter_calls == 0


@pytest.mark.integration
def test_trust_provisional_blocks_without_queue() -> None:
    event = valid_published_event()
    event["trust_state"] = "PROVISIONAL"
    plan = valid_plan_document()
    object.__setattr__(plan, "trust_state", "PROVISIONAL")
    store, _reader = _execute(event, plan)
    run = next(iter(store.runs.values()))
    assert run["error_code"] == Layer2ErrorCode.L2_TRUST_STATE_BLOCKED
    assert len(store.outbox) == 0


@pytest.mark.integration
def test_catalog_and_asset_mismatches_do_not_queue() -> None:
    event = valid_published_event()
    event["asset_id"] = str(uuid4())
    store, _reader = _execute(event, valid_plan_document())
    assert next(iter(store.runs.values()))["error_code"] == Layer2ErrorCode.L2_ASSET_ID_MISMATCH
    assert len(store.snapshots) == 0
    assert len(store.outbox) == 0
    assert store.source_adapter_calls == 0


@pytest.mark.integration
def test_unsupported_processor_is_blocked_not_queued() -> None:
    plan = valid_plan_document()
    object.__setattr__(plan, "recommended_processors", ("DOCUMENT_EXTRACTION",))
    store, _reader = _execute(valid_published_event(), plan)
    run = next(iter(store.runs.values()))
    assert run["status"] == ProcessingRunStatus.BLOCKED.value
    assert run["error_code"] == Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED
    assert len(store.outbox) == 0
