"""US2: delivery, semantic, and tamper-hash idempotency."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.outbox import ENQUEUE_STRUCTURED_EXTRACTION, logical_outbox_key
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    EVENT_ID,
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)


class _AuditProbe:
    def __init__(self) -> None:
        self.conflicts: list[dict[str, object]] = []

    def record_idempotency_conflict(
        self,
        *,
        tenant_id: str,
        correlation_id: UUID,
        event_id: UUID,
        run_id: UUID | None,
    ) -> None:
        self.conflicts.append(
            {
                "tenant_id": tenant_id,
                "correlation_id": correlation_id,
                "event_id": event_id,
                "run_id": run_id,
            }
        )


def _use_case(
    store: MemoryIntakeStore, *, audit: _AuditProbe | None = None
) -> IngestPublishedAsset:
    return IngestPublishedAsset(
        store,
        FakePlanReader(valid_plan_document()),
        intake_policy(),
        FixedClock(NOW),
        audit=audit,
    )


@pytest.mark.unit
def test_logical_outbox_key_is_tenant_run_and_command_type() -> None:
    run_id = uuid4()
    assert logical_outbox_key(TENANT, run_id, ENQUEUE_STRUCTURED_EXTRACTION) == (
        TENANT,
        run_id,
        ENQUEUE_STRUCTURED_EXTRACTION,
    )


@pytest.mark.unit
def test_same_event_redelivery_returns_existing_run() -> None:
    store = MemoryIntakeStore()
    use_case = _use_case(store)
    first = use_case.execute(valid_published_event())
    second = use_case.execute(valid_published_event())

    assert first.created is True
    assert second.created is False
    assert second.run_id == first.run_id
    assert second.snapshot_id == first.snapshot_id
    assert second.inbox_status is InboxStatus.DEDUPLICATED
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1
    inbox = store.inbox[(TENANT, EVENT_ID)]
    assert inbox["status"] == InboxStatus.DEDUPLICATED.value
    assert inbox["payload_sha256"] == store.inbox[(TENANT, EVENT_ID)]["payload_sha256"]


@pytest.mark.unit
def test_semantic_duplicate_shares_one_run() -> None:
    store = MemoryIntakeStore()
    use_case = _use_case(store)
    first = use_case.execute(valid_published_event())
    other = valid_published_event()
    other["event_id"] = str(uuid4())
    second = use_case.execute(other)

    assert second.run_id == first.run_id
    assert second.created is False
    assert second.inbox_status is InboxStatus.DEDUPLICATED
    assert len(store.runs) == 1
    assert len(store.snapshots) == 1
    assert len(store.outbox) == 1
    assert len(store.inbox) == 2


@pytest.mark.unit
def test_tampered_payload_is_conflict_and_does_not_mutate_run() -> None:
    store = MemoryIntakeStore()
    audit = _AuditProbe()
    use_case = _use_case(store, audit=audit)
    first = use_case.execute(valid_published_event())
    fingerprint = next(iter(store.runs.values()))["plan_fingerprint"]
    tampered = valid_published_event()
    tampered["catalog_ref"] = "ERP_DB.public.tbl_tampered"

    with pytest.raises(Layer2Error) as error:
        use_case.execute(tampered)

    assert error.value.code == Layer2ErrorCode.L2_IDEMPOTENCY_CONFLICT
    assert error.value.retryable is False
    assert len(store.runs) == 1
    assert next(iter(store.runs.values()))["plan_fingerprint"] == fingerprint
    assert next(iter(store.runs.values()))["run_id"] == first.run_id
    assert len(audit.conflicts) == 1
    assert audit.conflicts[0]["event_id"] == EVENT_ID
    assert audit.conflicts[0]["run_id"] == first.run_id
    assert first.status is ProcessingRunStatus.QUEUED
