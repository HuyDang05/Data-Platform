"""ETag If-Match: no silent overwrite; field names in the conflict report."""

from __future__ import annotations

from uuid import uuid4

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_errors import field_diff_names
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


def test_field_diff_names_are_keys_only() -> None:
    diff = field_diff_names(
        {"owner": "hr", "tags": ["EMAIL"]},
        {"owner": "external-editor", "tags": ["EMAIL"]},
    )
    assert diff == ("owner",)


def test_fake_if_match_does_not_overwrite() -> None:
    catalog = FakeCatalog()
    created = catalog.upsert(
        tenant_id="synthetic-tenant",
        catalog_fqn="synthetic-tenant.src.public.tbl_24",
        catalog_kind="TABLE",
        body={"owner": "hr", "object_name": "tbl_24"},
        etag=None,
    )
    mutated = catalog.mutate_external(
        "synthetic-tenant", created.catalog_fqn, owner="external-editor"
    )
    try:
        catalog.upsert(
            tenant_id="synthetic-tenant",
            catalog_fqn=created.catalog_fqn,
            catalog_kind="TABLE",
            body={"owner": "hr", "object_name": "tbl_24"},
            etag=created.etag,
        )
    except PublicationContractError as error:
        assert str(error.code) == Layer1V7ErrorCode.CATALOG_ETAG_CONFLICT.value
    else:
        raise AssertionError("expected CATALOG_ETAG_CONFLICT")
    current = catalog.get_by_fqn("synthetic-tenant", created.catalog_fqn)
    assert current is not None
    assert current.etag == mutated.etag
    assert current.body["owner"] == "external-editor"


def test_execute_conflict_when_external_etag_changes() -> None:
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
        idempotency_key="f007-etag-0001",
        context=_context(),
    )
    succeeded = execute.execute(first.publication.tenant_id, first.publication.id)
    assert succeeded.status is PublicationStatus.SUCCEEDED
    stored_body = dict(catalog.get_by_fqn(succeeded.tenant_id, succeeded.catalog_ref or "").body)
    catalog.mutate_external(succeeded.tenant_id, succeeded.catalog_ref or "")
    second = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=2,
        idempotency_key="f007-etag-0002",
        context=_context(),
    )
    conflicted = execute.execute(second.publication.tenant_id, second.publication.id)
    assert conflicted.status is PublicationStatus.CONFLICT
    assert conflicted.error_code == Layer1V7ErrorCode.CATALOG_ETAG_CONFLICT.value
    seen = catalog.get_by_fqn(succeeded.tenant_id, succeeded.catalog_ref or "")
    assert seen is not None
    assert seen.body["owner"] == "external-editor"
    assert seen.body["object_name"] == stored_body["object_name"]
    assert unit.reports
    assert unit.reports[0]["result"] == "ETAG_CONFLICT"
    assert "owner" in unit.reports[0]["field_diff"]["fields"]
    assert not any(item["event_type"] == "layer1.asset.published" for item in unit.outbox[2:])


def test_ambiguous_write_gets_by_fqn_before_retry_create() -> None:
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
    catalog.inject_write_ambiguous()
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-etag-amb-0001",
        context=_context(),
    )
    publication = ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert publication.status is PublicationStatus.SUCCEEDED
    assert catalog.created_count == 1
    assert catalog.entity_count() == 1
