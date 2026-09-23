"""E2E AC: Fixture B ProcessingPlan READY, ordered events, no samples."""

from __future__ import annotations

import json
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
from integration.layer1.test_f005_rule_only import NOW
from integration.layer1.test_f007_processing_plan import _customers, _verified
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
)


@pytest.mark.e2e
def test_fixture_b_handoff_plan_and_published_event() -> None:
    asset_id = uuid4()
    asset, version = _customers(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=_verified(),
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
        idempotency_key="f007-e2e-b-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    loaded = GetPublication(repo).execute(result.publication.id, _context())
    assert loaded.status is PublicationStatus.SUCCEEDED
    assert loaded.processing_plan_id is not None
    plan = GetProcessingPlan(repo).execute(loaded.processing_plan_id, _context())
    assert plan.status is ProcessingPlanStatus.READY
    assert plan.schema_version == "1.0"
    assert "STRUCTURED_EXTRACTION" in plan.recommended_processors
    assert loaded.catalog_ref is not None
    assert loaded.catalog_ref.endswith(".public.customers")
    published = unit.outbox[1]["payload"]
    assert published["event_type"] == "layer1.asset.published"
    assert published["processing_plan_id"] == str(plan.processing_plan_id)
    assert published["asset_id"] == str(loaded.asset_id)
    assert published["asset_version"] == loaded.asset_version
    assert published["catalog_ref"] == loaded.catalog_ref
    assert [item["event_type"] for item in unit.outbox] == [
        "catalog.publication_succeeded",
        "layer1.asset.published",
    ]
    dumped = json.dumps(
        [*[item["payload"] for item in unit.outbox], dict(plan.catalog_ref or {})]
    ).casefold()
    assert "sample" not in dumped
    assert catalog.created_count == 1
    assert catalog.upsert_count == 1
