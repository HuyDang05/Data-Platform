"""Catalog success then outbox fail/replay. No duplicate FQN or plan."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.dispatch_publication_outbox import (
    DispatchPublicationOutbox,
    InProcessPublicationOutboxSink,
)
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.domain.publication_states import OutboxState, PublicationStatus
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
    _tbl24,
)


class _BrokerDownSink:
    def deliver(self, event_type: str, payload: object) -> None:
        del event_type, payload
        raise RuntimeError("broker down")


@pytest.mark.integration
def test_catalog_success_outbox_fail_then_replay() -> None:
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
        idempotency_key="f007-outbox-int-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    loaded = GetPublication(repo).execute(result.publication.id, _context())
    assert loaded.status is PublicationStatus.SUCCEEDED
    assert catalog.created_count == 1
    event_ids = [item["event_id"] for item in unit.outbox]
    payload_ids = [str(item["payload"]["event_id"]) for item in unit.outbox]

    DispatchPublicationOutbox(repo, _BrokerDownSink()).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert [item["state"] for item in unit.outbox] == [
        OutboxState.FAILED.value,
        OutboxState.FAILED.value,
    ]

    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert catalog.created_count == 1
    assert catalog.entity_count() == 1
    assert len(unit.plans) == 1
    assert [item["event_id"] for item in unit.outbox] == event_ids

    sink = InProcessPublicationOutboxSink()
    replayed = DispatchPublicationOutbox(repo, sink).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert [item.state for item in replayed.sent] == [OutboxState.SENT, OutboxState.SENT]
    assert [str(item.payload["event_id"]) for item in replayed.sent] == payload_ids
    assert [item["event_type"] for item in sink.delivered] == [
        "catalog.publication_succeeded",
        "layer1.asset.published",
    ]
    asserted_published = [
        item for item in sink.delivered if item["event_type"] == "layer1.asset.published"
    ]
    assert len(asserted_published) == 1
    still = GetPublication(repo).execute(result.publication.id, _context())
    assert still.status is PublicationStatus.SUCCEEDED
    assert still.processing_plan_id == loaded.processing_plan_id
    assert catalog.created_count == 1
