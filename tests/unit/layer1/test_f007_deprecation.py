"""US7: missing threshold deprecates catalog entity; never hard-deletes."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.deprecate_catalog_entity import (
    DeprecateCatalogEntity,
)
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.publication_states import CatalogTrustState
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


def _stack() -> tuple[_PubUnit, _Repo, FakeCatalog, object, object]:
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
        idempotency_key="f007-deprecate-unit-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    return unit, repo, catalog, policy, result.publication


def test_fake_mark_deprecated_keeps_entity() -> None:
    catalog = FakeCatalog()
    created = catalog.upsert(
        tenant_id=TENANT,
        catalog_fqn=f"{TENANT}.src.public.tbl_24",
        catalog_kind="TABLE",
        body={"trust_state": "VERIFIED", "object_name": "tbl_24"},
        etag=None,
    )
    updated = catalog.mark_deprecated(TENANT, created.catalog_fqn)
    assert catalog.entity_count() == 1
    assert catalog.get_by_fqn(TENANT, created.catalog_fqn) is updated
    assert updated.body["trust_state"] == CatalogTrustState.DEPRECATED.value
    assert updated.body["lifecycle"] == "DEPRECATED"
    assert updated.external_id == created.external_id
    assert not hasattr(catalog, "delete")


def test_below_threshold_does_not_deprecate() -> None:
    _unit, repo, catalog, policy, publication = _stack()
    outcome = DeprecateCatalogEntity(repo, catalog, policy).execute(
        publication.asset_id,
        missing_runs=2,
        context=_context(),
    )
    assert outcome.deprecated is False
    assert outcome.entity is not None
    assert outcome.entity.body["trust_state"] == "VERIFIED"
    assert catalog.entity_count() == 1


def test_three_missing_runs_deprecates_without_hard_delete() -> None:
    unit, repo, catalog, policy, publication = _stack()
    assert policy.missing_runs_before_deprecate == 3
    outcome = DeprecateCatalogEntity(repo, catalog, policy).execute(
        publication.asset_id,
        missing_runs=3,
        context=_context(),
    )
    assert outcome.deprecated is True
    assert outcome.entity is not None
    assert outcome.entity.body["trust_state"] == CatalogTrustState.DEPRECATED.value
    assert catalog.entity_count() == 1
    loaded = GetPublication(repo).execute(publication.id, _context())
    assert loaded.id == publication.id
    history = GetPublication(repo).list_for_asset(publication.asset_id, _context())
    assert len(history) == 1
    assert history[0].catalog_ref == loaded.catalog_ref
    assert unit.publications[publication.id].catalog_ref is not None


def test_missing_asset_is_not_found() -> None:
    _unit, repo, catalog, policy, _publication = _stack()
    with pytest.raises(PublicationContractError) as missing:
        DeprecateCatalogEntity(repo, catalog, policy).execute(
            uuid4(),
            missing_runs=3,
            context=_context(),
        )
    assert missing.value.code == Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND.value
