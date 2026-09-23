"""US8: reconciliation outcomes; governed annotations stay internal."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

from data_platform.layer1.application.ports.external_catalog import CatalogEntity
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.reconcile_publication import (
    ReconcilePublication,
    ReconciliationOutcome,
    classify_catalog_reconciliation,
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


def _entity(**overrides: object) -> CatalogEntity:
    payload = {
        "external_id": "om-1",
        "catalog_fqn": f"{TENANT}.src.public.tbl_24",
        "catalog_kind": "TABLE",
        "external_version": "1",
        "etag": 'W/"1"',
        "body": {"owner": "hr", "trust_state": "VERIFIED"},
    }
    payload.update(overrides)
    return CatalogEntity(**payload)  # type: ignore[arg-type]


def test_classify_internal_newer_drift_and_external_missing() -> None:
    desired = {"owner": "hr", "trust_state": "VERIFIED"}
    assert (
        classify_catalog_reconciliation(
            desired_body=desired,
            desired_version=2,
            stored_etag='W/"1"',
            seen=_entity(),
            unreachable=False,
            mapping_supported=True,
        )
        is ReconciliationOutcome.INTERNAL_NEWER
    )
    assert (
        classify_catalog_reconciliation(
            desired_body=desired,
            desired_version=1,
            stored_etag='W/"1"',
            seen=_entity(body={"owner": "external-editor", "trust_state": "VERIFIED"}),
            unreachable=False,
            mapping_supported=True,
        )
        is ReconciliationOutcome.DRIFT_DETECTED
    )
    assert (
        classify_catalog_reconciliation(
            desired_body=desired,
            desired_version=1,
            stored_etag=None,
            seen=None,
            unreachable=False,
            mapping_supported=True,
        )
        is ReconciliationOutcome.EXTERNAL_MISSING
    )


def _published() -> tuple[_PubUnit, _Repo, FakeCatalog, object, object]:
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
            "verified_value": "employee",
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
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-recon-unit-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(
        result.publication.tenant_id,
        result.publication.id,
    )
    return unit, repo, catalog, policy, result.publication


def test_drift_does_not_copy_external_owner_into_annotations() -> None:
    unit, repo, catalog, policy, publication = _published()
    succeeded = unit.publications[publication.id]
    catalog.mutate_external(TENANT, succeeded.catalog_ref or "", owner="external-editor")
    before = tuple(dict(item) for item in unit.verified)
    report = ReconcilePublication(
        repo, catalog, FileCatalogMapping(), policy, FixedClock(NOW)
    ).execute(publication.id, _context())
    assert report.outcome is ReconciliationOutcome.DRIFT_DETECTED
    assert "owner" in report.field_diff
    assert unit.verified == list(before)
    assert not policy.bidirectional_fields
    assert unit.reports[-1]["result"] == ReconciliationOutcome.DRIFT_DETECTED.value


def test_internal_newer_and_external_missing_reports() -> None:
    unit, repo, catalog, policy, publication = _published()
    succeeded = unit.publications[publication.id]
    unit.persist_publication(replace(succeeded, desired_catalog_version=2))
    newer = ReconcilePublication(
        repo, catalog, FileCatalogMapping(), policy, FixedClock(NOW)
    ).execute(publication.id, _context())
    assert newer.outcome is ReconciliationOutcome.INTERNAL_NEWER
    assert newer.internal_version == 2
    assert newer.external_version == "1"
    catalog.evict(TENANT, succeeded.catalog_ref or "")
    missing = ReconcilePublication(
        repo, catalog, FileCatalogMapping(), policy, FixedClock(NOW)
    ).execute(publication.id, _context())
    assert missing.outcome is ReconciliationOutcome.EXTERNAL_MISSING
    assert unit.verified
    glossary = [item for item in unit.verified if item.get("annotation_type") == "GLOSSARY"]
    assert glossary[0]["verified_value"] == "employee"
