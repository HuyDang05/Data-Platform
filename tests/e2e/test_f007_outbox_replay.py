"""E2E AC-007: broker fail after catalog success; outbox replay only."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.dispatch_publication_outbox import (
    DispatchPublicationOutbox,
    InProcessPublicationOutboxSink,
)
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_processing_plan import GetProcessingPlan
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.domain.publication_states import OutboxState, PublicationStatus
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW
from integration.layer1.test_f007_processing_plan import _customers, _verified
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
)


class _BrokerFailSink:
    def deliver(self, event_type: str, payload: object) -> None:
        del event_type, payload
        raise RuntimeError("AC-007 broker fail")


@pytest.mark.e2e
def test_ac007_broker_fail_replays_outbox_without_catalog_duplicate() -> None:
    asset_id = uuid4()
    asset, version = _customers(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=_verified(),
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
        idempotency_key="f007-e2e-ac007-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    loaded = GetPublication(repo).execute(result.publication.id, _context())
    assert loaded.status is PublicationStatus.SUCCEEDED
    assert loaded.processing_plan_id is not None
    plan = GetProcessingPlan(repo).execute(loaded.processing_plan_id, _context())
    published = next(
        item for item in unit.outbox if item["event_type"] == "layer1.asset.published"
    )
    published_event_id = str(published["payload"]["event_id"])

    DispatchPublicationOutbox(repo, _BrokerFailSink()).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert all(item["state"] == OutboxState.FAILED.value for item in unit.outbox)

    sink = InProcessPublicationOutboxSink()
    replayed = DispatchPublicationOutbox(repo, sink).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    delivered_published = [
        item for item in sink.delivered if item["event_type"] == "layer1.asset.published"
    ]
    assert len(delivered_published) == 1
    assert delivered_published[0]["payload"]["event_id"] == published_event_id
    assert {item.state for item in replayed.sent} == {OutboxState.SENT}
    assert catalog.created_count == 1
    assert catalog.entity_count() == 1
    assert catalog.get_by_fqn(loaded.tenant_id, loaded.catalog_ref or "") is not None
    same_plan = GetProcessingPlan(repo).execute(loaded.processing_plan_id, _context())
    assert same_plan.processing_plan_id == plan.processing_plan_id
    assert GetPublication(repo).execute(result.publication.id, _context()).status is (
        PublicationStatus.SUCCEEDED
    )
