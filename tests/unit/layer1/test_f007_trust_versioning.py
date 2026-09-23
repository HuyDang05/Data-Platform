"""US6: STALE is never presented as VERIFIED; new version keeps FQN."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_processing_plan import GetProcessingPlan
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_projection import (
    map_sql_catalog_body,
    projected_trust_state,
)
from data_platform.layer1.domain.processing_plan import create_processing_plan
from data_platform.layer1.domain.publication_eligibility import (
    PublicationEligibilityInput,
    assert_publication_eligible,
    trust_state_from_annotations,
)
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
from unit.layer1.test_f007_processing_plan import _draft
from unit.layer1.test_f007_sql_projection import _metadata


def _verified() -> list[dict[str, object]]:
    return [{"status": "VERIFIED", "effective": True}]


def test_projection_does_not_present_stale_as_verified() -> None:
    assert projected_trust_state("STALE") == "STALE"
    assert projected_trust_state("REJECTED") == "REJECTED"
    body = map_sql_catalog_body(
        metadata=_metadata(),
        display_name="Friendly Employees",
        owner="hr",
        domain="HR",
        glossary_terms=(),
        tags=(),
        trust_state="STALE",
    )
    assert body["trust_state"] == "STALE"
    assert body["trust_state"] != "VERIFIED"


def test_stale_first_publish_is_blocked_but_existing_entity_can_update() -> None:
    with pytest.raises(PublicationContractError) as blocked:
        assert_publication_eligible(
            PublicationEligibilityInput(
                caller_tenant_id="local-demo",
                asset_tenant_id="local-demo",
                asset_version=1,
                asset_exists=True,
                trust_state="STALE",
                lifecycle="ACTIVE",
                glossary_approved=True,
                unresolved_security_conflict=False,
                asset_type="TABLE",
                mapping_supported=True,
            )
        )
    assert blocked.value.code == Layer1V7ErrorCode.ASSET_STALE.value
    assert_publication_eligible(
        PublicationEligibilityInput(
            caller_tenant_id="local-demo",
            asset_tenant_id="local-demo",
            asset_version=1,
            asset_exists=True,
            trust_state="STALE",
            lifecycle="ACTIVE",
            glossary_approved=True,
            unresolved_security_conflict=False,
            asset_type="TABLE",
            mapping_supported=True,
            existing_catalog_entity=True,
        )
    )
    assert trust_state_from_annotations(({"status": "STALE", "effective": True},)) == "STALE"


def test_ready_plan_can_be_stale_or_superseded() -> None:
    ready = _draft().mark_ready(
        {
            "external_id": "om-1",
            "catalog_fqn": f"{TENANT}.{SOURCE_ID}.public.customers",
            "catalog_kind": "TABLE",
        }
    )
    assert ready.mark_stale().status is ProcessingPlanStatus.STALE
    assert ready.supersede().status is ProcessingPlanStatus.SUPERSEDED
    with pytest.raises(PublicationContractError):
        create_processing_plan(
            tenant_id=TENANT,
            asset_id=uuid4(),
            asset_version=1,
            asset_type="TABLE",
            trust_state=CatalogTrustState.VERIFIED,
            source_id=SOURCE_ID,
            source_type="POSTGRESQL",
            raw_reference="CRM.public.customers",
            recommended_processors=("STRUCTURED_EXTRACTION",),
            correlation_id=uuid4(),
            created_at=NOW,
        ).supersede().mark_stale()


def test_stale_annotations_update_catalog_and_retire_ready_plan() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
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
    first = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-trust-unit-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        first.publication.tenant_id,
        first.publication.id,
    )
    old_plan_id = unit.publications[first.publication.id].processing_plan_id
    assert old_plan_id is not None
    unit.verified = [{"status": "STALE", "effective": True}]
    second = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-trust-unit-0002",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        second.publication.tenant_id,
        second.publication.id,
    )
    entity = catalog.get_by_fqn(TENANT, unit.publications[first.publication.id].catalog_ref or "")
    assert entity is not None
    assert entity.body["trust_state"] == "STALE"
    assert catalog.entity_count() == 1
    retired = GetProcessingPlan(repo).execute(old_plan_id, _context())
    assert retired.status is ProcessingPlanStatus.STALE
    current = unit.publications[second.publication.id]
    assert current.processing_plan_id is not None
    updated = GetProcessingPlan(repo).execute(current.processing_plan_id, _context())
    assert updated.status is ProcessingPlanStatus.STALE
    assert updated.trust_state is CatalogTrustState.STALE
    assert not any(
        item["event_type"] == "layer1.asset.published"
        and item["publication_id"] == second.publication.id
        for item in unit.outbox
    )
