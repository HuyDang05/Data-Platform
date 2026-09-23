"""ProcessingPlan v1 validation: READY only after catalog, schema 1.0 only."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.processing_plan import ProcessingPlan, create_processing_plan
from data_platform.layer1.domain.publication_states import CatalogTrustState, ProcessingPlanStatus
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


def _draft(**overrides: object) -> ProcessingPlan:
    payload = {
        "tenant_id": TENANT,
        "asset_id": uuid4(),
        "asset_version": 1,
        "asset_type": "TABLE",
        "trust_state": CatalogTrustState.VERIFIED,
        "source_id": SOURCE_ID,
        "source_type": "POSTGRESQL",
        "raw_reference": "CRM.public.customers",
        "recommended_processors": ("STRUCTURED_EXTRACTION",),
        "correlation_id": uuid4(),
        "created_at": NOW,
    }
    payload.update(overrides)
    return create_processing_plan(**payload)  # type: ignore[arg-type]


def test_create_requires_processors_and_schema_1_0() -> None:
    plan = _draft()
    assert plan.status is ProcessingPlanStatus.DRAFT
    assert plan.schema_version == "1.0"
    assert plan.catalog_ref is None
    with pytest.raises(PublicationContractError) as missing:
        _draft(recommended_processors=())
    assert missing.value.code == Layer1V7ErrorCode.PROCESSING_PLAN_INVALID.value
    with pytest.raises(PublicationContractError) as version:
        _draft(schema_version="2.0")
    assert version.value.code == Layer1V7ErrorCode.CONTRACT_VERSION_UNSUPPORTED.value


def test_ready_requires_catalog_ref_after_success() -> None:
    plan = _draft()
    with pytest.raises(PublicationContractError) as missing:
        plan.mark_ready({"external_id": "om-1"})
    assert missing.value.code == Layer1V7ErrorCode.PROCESSING_PLAN_INVALID.value
    ready = plan.mark_ready(
        {
            "external_id": "om-1",
            "catalog_fqn": f"{TENANT}.{SOURCE_ID}.public.customers",
            "catalog_kind": "TABLE",
        }
    )
    assert ready.status is ProcessingPlanStatus.READY
    with pytest.raises(PublicationContractError) as again:
        ready.mark_ready(
            {
                "external_id": "om-1",
                "catalog_fqn": f"{TENANT}.{SOURCE_ID}.public.customers",
                "catalog_kind": "TABLE",
            }
        )
    assert again.value.code == Layer1V7ErrorCode.PROCESSING_PLAN_NOT_READY.value


def test_invalid_plan_skips_published_event() -> None:
    class _NoProcessors(FileCatalogMapping):
        def recommended_processors(self, asset_type: str) -> tuple[str, ...]:
            del asset_type
            return ()

    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = _NoProcessors()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-plan-invalid-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    types = [str(item["event_type"]) for item in unit.outbox]
    assert types == ["catalog.publication_succeeded"]
    assert unit.plans == {}
    publication = unit.publications[result.publication.id]
    assert publication.processing_plan_id is None
