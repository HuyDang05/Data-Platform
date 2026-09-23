"""US6: new asset version updates the same catalog FQN when identity is unchanged."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_processing_plan import GetProcessingPlan
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.domain.publication_states import ProcessingPlanStatus, PublicationStatus
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW, TENANT, _version
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
    _tbl24,
)


@pytest.mark.integration
def test_new_asset_version_updates_same_fqn_and_supersedes_plan() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    next_version = replace(version, version_number=2, fingerprint="d" * 64)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version, (asset_id, 2): next_version},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    first = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-trust-int-v1",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        first.publication.tenant_id,
        first.publication.id,
    )
    loaded = GetPublication(repo).execute(first.publication.id, _context())
    old_plan_id = loaded.processing_plan_id
    assert old_plan_id is not None
    fqn = loaded.catalog_ref
    assert fqn is not None
    second = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=2,
        expected_catalog_version=2,
        idempotency_key="f007-trust-int-v2",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        second.publication.tenant_id,
        second.publication.id,
    )
    updated = GetPublication(repo).execute(second.publication.id, _context())
    assert updated.status is PublicationStatus.SUCCEEDED
    assert updated.catalog_ref == fqn
    assert catalog.entity_count() == 1
    assert catalog.created_count == 1
    assert catalog.upsert_count >= 2
    entity = catalog.get_by_fqn(TENANT, fqn)
    assert entity is not None
    assert entity.body["trust_state"] == "VERIFIED"
    retired = GetProcessingPlan(repo).execute(old_plan_id, _context())
    assert retired.status is ProcessingPlanStatus.SUPERSEDED
    assert updated.processing_plan_id is not None
    current = GetProcessingPlan(repo).execute(updated.processing_plan_id, _context())
    assert current.status is ProcessingPlanStatus.READY
    assert current.asset_version == 2
    assert current.processing_plan_id != old_plan_id


@pytest.mark.integration
def test_changed_natural_identity_does_not_merge_catalog_entities() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    renamed = _version(
        asset_id,
        ("employee_id", "full_name"),
        database="ERP_DB",
        object_name="tbl_24_renamed",
    )
    renamed = replace(renamed, version_number=2, fingerprint="e" * 64)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version, (asset_id, 2): renamed},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    first = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-trust-int-rename-1",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        first.publication.tenant_id,
        first.publication.id,
    )
    second = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=2,
        expected_catalog_version=1,
        idempotency_key="f007-trust-int-rename-2",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        second.publication.tenant_id,
        second.publication.id,
    )
    left = GetPublication(repo).execute(first.publication.id, _context())
    right = GetPublication(repo).execute(second.publication.id, _context())
    assert left.catalog_ref != right.catalog_ref
    assert catalog.entity_count() == 2
    assert catalog.created_count == 2
