"""E2E Fixture G AC-003: temporary catalog outage does not invent success."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_publication import GetPublication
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


@pytest.mark.e2e
def test_fixture_g_ac003_retrying_keeps_verified_and_skips_published_event() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    verified = [{"status": "VERIFIED", "effective": True}]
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
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-e2e-g-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    loaded = GetPublication(repo).execute(result.publication.id, _context())
    assert loaded.status is PublicationStatus.RETRYING
    assert loaded.error_code == Layer1V7ErrorCode.CATALOG_UNAVAILABLE.value
    assert loaded.catalog_ref is None
    assert loaded.processing_plan_id is None
    assert unit.verified == verified
    assert catalog.created_count == 0
    assert not any(item["event_type"] == "layer1.asset.published" for item in unit.outbox)
    assert unit.attempts[0].result == PublicationStatus.RETRYING.value
