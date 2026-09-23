"""Retryable catalog errors vs permanent failures that must not blind-retry."""

from __future__ import annotations

from uuid import uuid4

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_errors import publication_status_for_catalog_error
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


def test_unavailable_and_rate_limit_are_retrying() -> None:
    unavailable = PublicationContractError(
        Layer1V7ErrorCode.CATALOG_UNAVAILABLE,
        "down",
        retryable=True,
    )
    limited = PublicationContractError(
        Layer1V7ErrorCode.CATALOG_RATE_LIMITED,
        "slow",
        retryable=True,
    )
    assert publication_status_for_catalog_error(unavailable) is PublicationStatus.RETRYING
    assert publication_status_for_catalog_error(limited) is PublicationStatus.RETRYING


def test_mapping_payload_and_auth_are_failed_even_if_marked_retryable() -> None:
    for code in (
        Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED,
        Layer1V7ErrorCode.CATALOG_PAYLOAD_INVALID,
        Layer1V7ErrorCode.CATALOG_AUTH_ERROR,
        Layer1V7ErrorCode.CATALOG_PERMISSION_ERROR,
    ):
        error = PublicationContractError(code, "permanent", retryable=True)
        assert publication_status_for_catalog_error(error) is PublicationStatus.FAILED


def test_execute_maps_503_to_retrying_and_keeps_attempts() -> None:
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
    catalog.inject_503()
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-err-503-0001",
        context=_context(),
    )
    publication = ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert publication.status is PublicationStatus.RETRYING
    assert publication.error_code == Layer1V7ErrorCode.CATALOG_UNAVAILABLE.value
    assert len(unit.attempts) == 1
    assert unit.attempts[0].retryable is True
    assert catalog.created_count == 0
    assert not any(item["event_type"] == "layer1.asset.published" for item in unit.outbox)


def test_execute_maps_auth_error_to_failed_without_catalog_write() -> None:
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
    catalog.inject_error(Layer1V7ErrorCode.CATALOG_AUTH_ERROR, retryable=True)
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-err-auth-0001",
        context=_context(),
    )
    publication = ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert publication.status is PublicationStatus.FAILED
    assert publication.error_code == Layer1V7ErrorCode.CATALOG_AUTH_ERROR.value
    assert unit.attempts[0].retryable is False
    assert catalog.entity_count() == 0
