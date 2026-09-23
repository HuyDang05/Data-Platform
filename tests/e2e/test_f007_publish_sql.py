"""E2E Fixture A: VERIFIED tbl_24 enqueue → fake Table, catalog_ref present."""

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
def test_fixture_a_sql_mapping_enqueue_and_catalog_ref() -> None:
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
    dispatcher = _MemoryPublisher()
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), dispatcher, clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-e2e-a-0001",
        context=_context(),
    )
    assert result.created
    assert result.publication.status is PublicationStatus.PENDING
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    loaded = GetPublication(repo).execute(result.publication.id, _context())
    assert loaded.status is PublicationStatus.SUCCEEDED
    assert loaded.catalog_ref is not None
    assert loaded.catalog_ref.endswith(".public.tbl_24")
    entity = catalog.get_by_fqn(loaded.tenant_id, loaded.catalog_ref)
    assert entity is not None
    assert entity.body["object_name"] == "tbl_24"
    assert entity.body["columns"][0]["name"] == "employee_id"
    assert "Friendly" not in loaded.catalog_ref
