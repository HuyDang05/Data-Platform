"""AC-008: reconcile reports version/field diff; no reverse write of governed fields."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.reconcile_publication import (
    ReconcilePublication,
    ReconciliationOutcome,
)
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


@pytest.mark.integration
def test_ac008_reports_internal_newer_drift_and_external_missing() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    verified = [
        {
            "status": "VERIFIED",
            "effective": True,
            "annotation_type": "OWNER",
            "verified_value": "hr",
        },
        {
            "status": "VERIFIED",
            "effective": True,
            "annotation_type": "GLOSSARY",
            "verified_value": "payroll",
            "approved": True,
        },
        {
            "status": "VERIFIED",
            "effective": True,
            "annotation_type": "PII",
            "verified_value": "EMAIL",
        },
    ]
    unit = _PubUnit({asset_id: asset}, {(asset_id, 1): version}, verified=verified)
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    enqueued = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-ac008-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        enqueued.publication.tenant_id,
        enqueued.publication.id,
    )
    publication = unit.publications[enqueued.publication.id]
    fqn = publication.catalog_ref
    assert fqn is not None
    annotations = tuple(dict(item) for item in unit.verified)
    reconcilers = ReconcilePublication(repo, catalog, mapping, policy, clock)

    unit.persist_publication(replace(publication, desired_catalog_version=2))
    newer = reconcilers.execute(publication.id, _context())
    assert newer.outcome is ReconciliationOutcome.INTERNAL_NEWER
    assert newer.internal_version == 2
    assert newer.external_version == "1"

    unit.persist_publication(publication)
    catalog.mutate_external(TENANT, fqn, owner="external-editor")
    drift = reconcilers.execute(publication.id, _context())
    assert drift.outcome is ReconciliationOutcome.DRIFT_DETECTED
    assert "owner" in drift.field_diff
    assert "payroll" not in str(drift.field_diff)

    catalog.evict(TENANT, fqn)
    missing = reconcilers.execute(publication.id, _context())
    assert missing.outcome is ReconciliationOutcome.EXTERNAL_MISSING

    assert unit.verified == list(annotations)
    assert [item["result"] for item in unit.reports] == [
        ReconciliationOutcome.INTERNAL_NEWER.value,
        ReconciliationOutcome.DRIFT_DETECTED.value,
        ReconciliationOutcome.EXTERNAL_MISSING.value,
    ]
    assert policy.bidirectional_fields == ()
    assert catalog.get_by_fqn(TENANT, fqn) is None
    assert publication.catalog_ref == fqn
