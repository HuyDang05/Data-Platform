"""Credentials must never appear in catalog projection, plan, or events."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_projection import assert_no_secret_keys, build_projection
from data_platform.layer1.domain.processing_plan import create_processing_plan
from data_platform.layer1.domain.publication_events import (
    asset_published_event,
    catalog_publication_succeeded_event,
)
from data_platform.layer1.domain.publication_states import CatalogTrustState
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW, SOURCE_ID, TENANT
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
    _tbl24,
)


def test_projection_and_plan_reject_secret_keys() -> None:
    with pytest.raises(PublicationContractError) as projection:
        build_projection(
            tenant_id=TENANT,
            asset_id=uuid4(),
            asset_version=1,
            source_id=SOURCE_ID,
            schema_name="public",
            object_name="tbl_24",
            asset_type="TABLE",
            mapping_version="catalog-mapping-f007-v1",
            body={"catalog_kind": "TABLE", "password": "hidden"},
        )
    assert projection.value.code == Layer1V7ErrorCode.CATALOG_PAYLOAD_INVALID.value
    with pytest.raises(PublicationContractError) as plan:
        create_processing_plan(
            tenant_id=TENANT,
            asset_id=uuid4(),
            asset_version=1,
            asset_type="TABLE",
            trust_state=CatalogTrustState.VERIFIED,
            source_id=SOURCE_ID,
            source_type="POSTGRESQL",
            raw_reference="ERP_DB.public.tbl_24",
            recommended_processors=("STRUCTURED_EXTRACTION",),
            correlation_id=uuid4(),
            created_at=NOW,
            extra={"api_key": "k"},
        )
    assert plan.value.code == Layer1V7ErrorCode.PROCESSING_PLAN_INVALID.value
    with pytest.raises(PublicationContractError):
        assert_no_secret_keys({"nested": [{"token": "x"}]})


def test_execute_projection_plan_and_events_have_zero_credentials() -> None:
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
        idempotency_key="f007-secret-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    for projection in unit.projections:
        assert_no_secret_keys(projection.body)  # type: ignore[attr-defined]
    plan = next(iter(unit.plans.values()))
    assert_no_secret_keys(
        {
            "catalog_ref": dict(plan.catalog_ref or {}),
            "raw_reference": plan.raw_reference,
            "processors": list(plan.recommended_processors),
        }
    )
    for item in unit.outbox:
        assert_no_secret_keys(item["payload"])  # type: ignore[arg-type]
    publication = unit.publications[result.publication.id]
    catalog_publication_succeeded_event(
        tenant_id=publication.tenant_id,
        publication_id=publication.id,
        asset_id=publication.asset_id,
        asset_version=publication.asset_version,
        external_id=publication.external_id or "x",
        catalog_ref=publication.catalog_ref or "x",
        desired_version=publication.desired_catalog_version,
        external_version=publication.external_version or "1",
        correlation_id=publication.correlation_id,
        occurred_at=NOW,
    )
    assert publication.processing_plan_id is not None
    asset_published_event(
        tenant_id=publication.tenant_id,
        asset_id=publication.asset_id,
        asset_version=publication.asset_version,
        trust_state=plan.trust_state.value,
        catalog_ref=publication.catalog_ref or "x",
        processing_plan_id=publication.processing_plan_id,
        processing_plan_version=publication.processing_plan_version or 1,
        correlation_id=publication.correlation_id,
        occurred_at=NOW,
    )
    dumped = str(unit.outbox) + str(plan.catalog_ref)
    assert "password" not in dumped.casefold()
    assert "api_key" not in dumped.casefold()
    assert "token" not in dumped.casefold()
