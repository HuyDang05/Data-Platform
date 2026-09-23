"""Outbox states: PENDING→SENT, FAILED retry, catalog not recreated."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.dispatch_publication_outbox import (
    DispatchPublicationOutbox,
    InProcessPublicationOutboxSink,
)
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.publication_outbox import PublicationOutboxEvent
from data_platform.layer1.domain.publication_states import OutboxState
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW, TENANT
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
    _tbl24,
)


def _event(*, state: OutboxState) -> PublicationOutboxEvent:
    return PublicationOutboxEvent(
        event_id=uuid4(),
        event_type="layer1.asset.published",
        tenant_id=TENANT,
        publication_id=uuid4(),
        payload={"event_id": "stable"},
        correlation_id=uuid4(),
        occurred_at=NOW,
        state=state,
        schema_version="1.0",
    )


def test_pending_claim_sent_and_failed_retry() -> None:
    sent = _event(state=OutboxState.PENDING).claim().mark_sent()
    assert sent.state is OutboxState.SENT
    retried = _event(state=OutboxState.FAILED).claim().mark_sent()
    assert retried.state is OutboxState.SENT
    with pytest.raises(ValueError, match="illegal outbox transition"):
        sent.claim()


def test_dispatcher_sends_pending_without_catalog_recreate() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-outbox-unit-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    created = catalog.created_count
    entities = catalog.entity_count()
    sink = InProcessPublicationOutboxSink()
    dispatched = DispatchPublicationOutbox(repo, sink).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert len(dispatched.sent) == 2
    assert dispatched.failed == ()
    assert catalog.created_count == created
    assert catalog.entity_count() == entities
    assert [item["event_type"] for item in sink.delivered] == [
        "catalog.publication_succeeded",
        "layer1.asset.published",
    ]
    assert all(row["state"] == OutboxState.SENT.value for row in unit.outbox)


class _FailingSink:
    def deliver(self, event_type: str, payload: object) -> None:
        del event_type, payload
        raise RuntimeError("broker unavailable")


def test_failed_outbox_retry_keeps_event_id() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-outbox-unit-0002",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    original_ids = [str(item["payload"]["event_id"]) for item in unit.outbox]
    DispatchPublicationOutbox(repo, _FailingSink()).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert all(row["state"] == OutboxState.FAILED.value for row in unit.outbox)
    sink = InProcessPublicationOutboxSink()
    replayed = DispatchPublicationOutbox(repo, sink).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert len(replayed.sent) == 2
    assert [str(item.payload["event_id"]) for item in replayed.sent] == original_ids
    published = [item for item in sink.delivered if item["event_type"] == "layer1.asset.published"]
    assert len(published) == 1
    assert catalog.created_count == 1
    assert catalog.entity_count() == 1
    assert len(unit.plans) == 1


def test_dispatcher_skips_non_succeeded_and_missing() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-outbox-unit-0003",
        context=_context(),
    )
    skipped = DispatchPublicationOutbox(repo, InProcessPublicationOutboxSink()).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert skipped.sent == ()
    assert skipped.failed == ()
    with pytest.raises(PublicationContractError) as missing:
        DispatchPublicationOutbox(repo, InProcessPublicationOutboxSink()).execute(
            result.publication.tenant_id,
            uuid4(),
        )
    assert missing.value.code == Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND
