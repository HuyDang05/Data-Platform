"""Fixture B: CRM customers PII tags, quality gates, no sample description."""

from __future__ import annotations

import json
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_processing_plan import GetProcessingPlan
from data_platform.layer1.domain.metadata import DataAsset, MetadataVersion
from data_platform.layer1.domain.publication_states import ProcessingPlanStatus, PublicationStatus
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW, _asset, _version
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
)


def _customers(asset_id: UUID) -> tuple[DataAsset, MetadataVersion]:
    asset = _asset(asset_id)
    version = _version(
        asset_id,
        ("customer_id", "full_name", "email", "phone"),
        database="CRM",
        object_name="customers",
    )
    object.__setattr__(asset, "external_identity", version.canonical_metadata.identity)
    object.__setattr__(asset, "display_name", "customers")
    return asset, version


def _verified() -> list[dict[str, object]]:
    return [
        {
            "status": "VERIFIED",
            "effective": True,
            "annotation_type": "PII",
            "verified_value": "EMAIL",
        },
        {
            "status": "VERIFIED",
            "effective": True,
            "annotation_type": "PII",
            "verified_value": "PHONE",
        },
        {
            "status": "VERIFIED",
            "effective": True,
            "annotation_type": "QUALITY_GATE",
            "verified_value": "completeness",
            "expectation": "required",
        },
    ]


@pytest.mark.integration
def test_fixture_b_pii_quality_gates_and_no_samples() -> None:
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
        idempotency_key="f007-fixture-b-0001",
        context=_context(),
    )
    publication = ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    assert publication.status is PublicationStatus.SUCCEEDED
    assert publication.processing_plan_id is not None
    plan = GetProcessingPlan(repo).execute(publication.processing_plan_id, _context())
    assert plan.status is ProcessingPlanStatus.READY
    assert plan.schema_version == "1.0"
    assert "EMAIL" in plan.pii_summary
    assert "PHONE" in plan.pii_summary
    assert any(item.get("gate") == "completeness" for item in plan.quality_gates)
    entity = catalog.get_by_fqn(publication.tenant_id, publication.catalog_ref or "")
    assert entity is not None
    dumped = json.dumps(
        {
            "body": entity.body,
            "plan": {
                "catalog_ref": dict(plan.catalog_ref or {}),
                "raw_reference": plan.raw_reference,
                "pii": list(plan.pii_summary),
            },
            "events": [item["payload"] for item in unit.outbox],
        }
    ).casefold()
    assert "sample" not in dumped
    assert "password" not in dumped
    types = [str(item["event_type"]) for item in unit.outbox]
    assert types == ["catalog.publication_succeeded", "layer1.asset.published"]
    assert entity.body["object_name"] == "customers"
    assert "CRM.public.customers" in plan.raw_reference or plan.raw_reference.endswith(
        "public.customers"
    )
