"""E2E AC-002 / AC-004 / AC-005: redelivery, semantic duplicate, tamper hash."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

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
    EVENT_ID,
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)


class _AuditProbe:
    def __init__(self) -> None:
        self.conflicts: list[object] = []

    def record_idempotency_conflict(
        self,
        *,
        tenant_id: str,
        correlation_id: UUID,
        event_id: UUID,
        run_id: UUID | None,
    ) -> None:
        del tenant_id, correlation_id
        self.conflicts.append((event_id, run_id))


def _handler(
    store: MemoryIntakeStore, *, audit: _AuditProbe | None = None
) -> IntakePublishedAssetHandler:
    return IntakePublishedAssetHandler(
        IngestPublishedAsset(
            store,
            FakePlanReader(valid_plan_document()),
            intake_policy(),
            FixedClock(NOW),
            audit=audit,
        )
    )


def _message(event: dict[str, object]) -> dict[str, object]:
    return Layer2IntakeTaskV1(
        tenant_id=TENANT,
        correlation_id=CORRELATION,
        published_at=datetime(2026, 9, 28, 8, 0, tzinfo=UTC),
        event=event,
    ).model_dump(mode="json")


@pytest.mark.e2e
def test_ac002_sequential_redelivery_keeps_one_effective_run() -> None:
    store = MemoryIntakeStore()
    handler = _handler(store)
    first = handler.execute(_message(valid_published_event()))
    second = handler.execute(_message(valid_published_event()))

    assert first["run_id"] == second["run_id"]
    assert second["status"] == ProcessingRunStatus.QUEUED.value
    assert second["effective_result"] is True
    assert second["correlation_id"] == str(CORRELATION)
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1


@pytest.mark.e2e
def test_ac004_semantic_duplicate_shares_run() -> None:
    store = MemoryIntakeStore()
    handler = _handler(store)
    first = handler.execute(_message(valid_published_event()))
    other = valid_published_event()
    other["event_id"] = str(uuid4())
    second = handler.execute(_message(other))

    assert first["run_id"] == second["run_id"]
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1
    assert store.source_adapter_calls == 0


@pytest.mark.e2e
def test_ac005_tampered_payload_conflicts_and_audits() -> None:
    store = MemoryIntakeStore()
    audit = _AuditProbe()
    handler = _handler(store, audit=audit)
    first = handler.execute(_message(valid_published_event()))
    tampered = valid_published_event()
    tampered["catalog_ref"] = "ERP_DB.public.other"

    with pytest.raises(Layer2Error) as error:
        handler.execute(_message(tampered))

    assert error.value.code == Layer2ErrorCode.L2_IDEMPOTENCY_CONFLICT
    assert first["status"] == ProcessingRunStatus.QUEUED.value
    assert len(store.runs) == 1
    assert len(store.outbox) == 1
    assert audit.conflicts == [(EVENT_ID, UUID(str(first["run_id"])))]
    assert store.source_adapter_calls == 0
