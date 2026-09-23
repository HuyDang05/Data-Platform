"""AC-005: missing threshold deprecates catalog; publication history remains."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.deprecate_catalog_entity import (
    DeprecateCatalogEntity,
)
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.domain.publication_states import CatalogTrustState, PublicationStatus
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


@pytest.mark.integration
def test_ac005_missing_threshold_deprecates_without_deleting_history() -> None:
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
    enqueued = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-ac005-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        enqueued.publication.tenant_id,
        enqueued.publication.id,
    )
    published = GetPublication(repo).execute(enqueued.publication.id, _context())
    assert published.status is PublicationStatus.SUCCEEDED
    fqn = published.catalog_ref
    assert fqn is not None
    before = catalog.entity_count()
    skipped = DeprecateCatalogEntity(repo, catalog, policy).execute(
        asset_id,
        missing_runs=2,
        context=_context(),
    )
    assert skipped.deprecated is False
    outcome = DeprecateCatalogEntity(repo, catalog, policy).execute(
        asset_id,
        missing_runs=3,
        context=_context(),
    )
    assert outcome.deprecated is True
    entity = catalog.get_by_fqn(TENANT, fqn)
    assert entity is not None
    assert entity.body["trust_state"] == CatalogTrustState.DEPRECATED.value
    assert catalog.entity_count() == before
    history = GetPublication(repo).list_for_asset(asset_id, _context())
    assert len(history) == 1
    assert history[0].id == published.id
    assert history[0].catalog_ref == fqn
    still = GetPublication(repo).execute(published.id, _context())
    assert still.status is PublicationStatus.SUCCEEDED
    assert still.catalog_ref == fqn
    assert unit.references
