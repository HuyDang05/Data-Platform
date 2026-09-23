"""Idempotent publication: same key, same desired version, duplicate worker."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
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


def _stack() -> tuple[EnqueuePublication, ExecutePublication, FakeCatalog, object]:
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
    return enqueue, execute, catalog, asset_id


def test_same_idempotency_key_returns_same_publication() -> None:
    enqueue, _execute, _catalog, asset_id = _stack()
    first = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-idem-0001",
        context=_context(),
    )
    second = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-idem-0001",
        context=_context(),
    )
    assert first.created
    assert not second.created
    assert second.publication.id == first.publication.id
    assert second.publication.desired_catalog_version == 1


def test_same_key_different_desired_version_conflicts() -> None:
    enqueue, _execute, _catalog, asset_id = _stack()
    enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-idem-0002",
        context=_context(),
    )
    with pytest.raises(PublicationContractError) as error:
        enqueue.execute(
            asset_id,
            asset_version=1,
            expected_catalog_version=2,
            idempotency_key="f007-idem-0002",
            context=_context(),
        )
    assert error.value.code == Layer1V7ErrorCode.PUBLICATION_VERSION_CONFLICT.value


def test_duplicate_worker_delivery_does_not_create_second_table() -> None:
    enqueue, execute, catalog, asset_id = _stack()
    result = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-idem-0003",
        context=_context(),
    )
    first = execute.execute(result.publication.tenant_id, result.publication.id)
    second = execute.execute(result.publication.tenant_id, result.publication.id)
    assert first.status is PublicationStatus.SUCCEEDED
    assert second.id == first.id
    assert catalog.created_count == 1
    assert catalog.entity_count() == 1
    assert catalog.upsert_count == 1
    assert second.catalog_ref == first.catalog_ref
