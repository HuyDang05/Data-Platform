"""E2E AC-007 / AC-010: tenant mismatch and unsupported processor fail closed."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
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


def _handler(store: MemoryIntakeStore, plan: object) -> IntakePublishedAssetHandler:
    return IntakePublishedAssetHandler(
        IngestPublishedAsset(store, FakePlanReader(plan), intake_policy(), FixedClock(NOW))
    )


def _message(event: dict[str, object]) -> dict[str, object]:
    return Layer2IntakeTaskV1(
        tenant_id=str(event["tenant_id"]),
        correlation_id=CORRELATION,
        published_at=datetime(2026, 9, 28, 8, 0, tzinfo=UTC),
        event=event,
    ).model_dump(mode="json")


@pytest.mark.e2e
def test_ac007_tenant_mismatch_blocks_without_extraction() -> None:
    store = MemoryIntakeStore()
    event = valid_published_event()
    event["tenant_id"] = "other-tenant"
    with pytest.raises(Layer2Error) as error:
        _handler(store, valid_plan_document()).execute(_message(event))
    assert error.value.code == Layer2ErrorCode.L2_TENANT_MISMATCH
    run = next(iter(store.runs.values()))
    assert run["status"] == ProcessingRunStatus.BLOCKED.value
    assert len(store.outbox) == 0
    assert store.source_adapter_calls == 0
    assert event["tenant_id"] != TENANT


@pytest.mark.e2e
def test_ac010_unsupported_processor_is_blocked_not_malformed() -> None:
    store = MemoryIntakeStore()
    plan = valid_plan_document()
    object.__setattr__(plan, "recommended_processors", ("DOCUMENT_EXTRACTION",))
    with pytest.raises(Layer2Error) as error:
        _handler(store, plan).execute(_message(valid_published_event()))
    assert error.value.code == Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED
    assert error.value.code != Layer2ErrorCode.L2_CONTRACT_INVALID
    run = next(iter(store.runs.values()))
    assert run["status"] == ProcessingRunStatus.BLOCKED.value
    assert len(store.outbox) == 0
    assert len(store.snapshots) == 0
    assert store.source_adapter_calls == 0
