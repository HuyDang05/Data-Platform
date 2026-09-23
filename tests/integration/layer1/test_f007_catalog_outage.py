"""Fixture G: catalog 503 leaves VERIFIED rows and does not publish."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.application.use_cases.retry_publication import RetryPublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode
from data_platform.layer1.domain.publication_states import PublicationStatus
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


@pytest.mark.integration
def test_fixture_g_503_retrying_verified_unchanged_no_published_event() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    verified = [
        {
            "status": "VERIFIED",
            "effective": True,
            "annotation_type": "OWNER",
            "verified_value": "hr",
        }
    ]
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=list(verified),
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    catalog.inject_503()
    clock = FixedClock(NOW)
    dispatcher = _MemoryPublisher()
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), dispatcher, clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-outage-g-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    loaded = GetPublication(repo).execute(result.publication.id, _context())
    assert loaded.status is PublicationStatus.RETRYING
    assert loaded.error_code == Layer1V7ErrorCode.CATALOG_UNAVAILABLE.value
    assert unit.verified == verified
    assert catalog.entity_count() == 0
    assert [item["event_type"] for item in unit.outbox] == []
    assert len(unit.attempts) == 1
    retried = RetryPublication(
        repo, mapping, policy, _AllowPublishers(), dispatcher, clock
    ).execute(
        loaded.id,
        idempotency_key="f007-outage-g-retry",
        context=_context(),
    )
    assert retried.publication.id == loaded.id
    assert retried.publication.status is PublicationStatus.RETRYING
    assert len(unit.attempts) == 1
    assert len(dispatcher.messages) == 2
