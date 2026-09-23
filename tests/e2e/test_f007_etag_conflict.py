"""E2E Fixture F AC-004: ETag conflict does not overwrite the catalog entity."""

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
def test_fixture_f_ac004_conflict_without_silent_overwrite() -> None:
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
        idempotency_key="f007-e2e-f-0001",
        context=_context(),
    )
    succeeded = execute.execute(first.publication.tenant_id, first.publication.id)
    mutated = catalog.mutate_external(succeeded.tenant_id, succeeded.catalog_ref or "")
    second = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=2,
        idempotency_key="f007-e2e-f-0002",
        context=_context(),
    )
    execute.execute(second.publication.tenant_id, second.publication.id)
    loaded = GetPublication(repo).execute(second.publication.id, _context())
    assert loaded.status is PublicationStatus.CONFLICT
    assert loaded.error_code == Layer1V7ErrorCode.CATALOG_ETAG_CONFLICT.value
    current = catalog.get_by_fqn(succeeded.tenant_id, succeeded.catalog_ref or "")
    assert current is not None
    assert current.etag == mutated.etag
    assert current.body["owner"] == "external-editor"
    assert unit.reports[0]["internal_version"] == loaded.desired_catalog_version
    assert unit.reports[0]["external_version"] == mutated.external_version
    assert not any(
        item["event_type"] == "layer1.asset.published" and item["publication_id"] == loaded.id
        for item in unit.outbox
    )
