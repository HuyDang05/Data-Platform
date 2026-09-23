"""E2E AC-002: replay publish does not duplicate publication or catalog Table."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_publication import GetPublication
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
def test_replay_ac002_same_publication_and_single_table() -> None:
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
    enqueue = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    )
    execute = ExecutePublication(repo, catalog, mapping, policy, clock)
    first = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-e2e-idem-0001",
        context=_context(),
    )
    replay = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-e2e-idem-0001",
        context=_context(),
    )
    assert first.created
    assert not replay.created
    assert replay.publication.id == first.publication.id
    execute.execute(first.publication.tenant_id, first.publication.id)
    execute.execute(first.publication.tenant_id, first.publication.id)
    loaded = GetPublication(repo).execute(first.publication.id, _context())
    assert loaded.status is PublicationStatus.SUCCEEDED
    assert catalog.created_count == 1
    assert catalog.entity_count() == 1
    assert len(unit.publications) == 1
    assert loaded.catalog_ref is not None
    assert loaded.catalog_ref.endswith(".public.tbl_24")
