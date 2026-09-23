"""US9: provisional publish is opt-in and never presented as VERIFIED."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.publication_eligibility import (
    PublicationEligibilityInput,
    assert_publication_eligible,
    restricted_sensitivity,
    trust_state_from_annotations,
)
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


def _eligible(**overrides: object) -> PublicationEligibilityInput:
    payload = {
        "caller_tenant_id": "local-demo",
        "asset_tenant_id": "local-demo",
        "asset_version": 1,
        "asset_exists": True,
        "trust_state": "PROVISIONAL",
        "lifecycle": "ACTIVE",
        "glossary_approved": True,
        "unresolved_security_conflict": False,
        "asset_type": "TABLE",
        "mapping_supported": True,
        "allow_verified": True,
        "allow_provisional": False,
    }
    payload.update(overrides)
    return PublicationEligibilityInput(**payload)  # type: ignore[arg-type]


def test_default_policy_disables_provisional() -> None:
    policy = FilePublicationPolicy().load()
    assert policy.allow_provisional is False
    with pytest.raises(PublicationContractError) as error:
        assert_publication_eligible(_eligible())
    assert error.value.code == Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE.value


def test_provisional_annotations_are_not_verified() -> None:
    assert trust_state_from_annotations(()) == CatalogTrustState.PROVISIONAL.value
    assert (
        trust_state_from_annotations(({"status": "PROVISIONAL", "effective": True},))
        == CatalogTrustState.PROVISIONAL.value
    )
    assert (
        trust_state_from_annotations(({"status": "VERIFIED", "effective": True},))
        == CatalogTrustState.VERIFIED.value
    )


def test_restricted_blocks_provisional_even_when_policy_allows() -> None:
    restricted = (
        {
            "status": "PROVISIONAL",
            "annotation_type": "SENSITIVITY",
            "verified_value": "RESTRICTED",
        },
    )
    assert restricted_sensitivity(restricted) is True
    with pytest.raises(PublicationContractError) as error:
        assert_publication_eligible(_eligible(allow_provisional=True, restricted=True))
    assert error.value.code == Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE.value
    assert_publication_eligible(_eligible(allow_provisional=True, restricted=False))


def test_policy_on_publishes_provisional_not_verified() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    unit = _PubUnit({asset_id: asset}, {(asset_id, 1): version})
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = replace(FilePublicationPolicy().load(), allow_provisional=True)
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-prov-unit-0001",
        context=_context(),
    )
    published = ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    entity = catalog.get_by_fqn(TENANT, published.catalog_ref or "")
    assert entity is not None
    assert entity.body["trust_state"] == CatalogTrustState.PROVISIONAL.value
    assert entity.body["trust_state"] != CatalogTrustState.VERIFIED.value
    plan = next(iter(unit.plans.values()))
    assert plan.trust_state is CatalogTrustState.PROVISIONAL
    published_event = next(
        item for item in unit.outbox if item["event_type"] == "layer1.asset.published"
    )
    assert published_event["payload"]["trust_state"] == CatalogTrustState.PROVISIONAL.value
